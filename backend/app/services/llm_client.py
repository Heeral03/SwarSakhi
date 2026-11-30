"""Thin client for an OpenAI-compatible chat endpoint (Groq by default), built on httpx.

Never logs or puts into an exception: the API key, the recap, or a response body. Error
bodies can echo the model's output, which holds words from the recap.
"""

import json
import logging
import math
import time
from collections.abc import Callable
from typing import Protocol, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.config import get_settings

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 30.0
MAX_RATE_LIMIT_TRIES = 3
MAX_RATE_LIMIT_WAIT = 30.0
DEFAULT_RETRY_AFTER = 5.0

Output = TypeVar("Output", bound=BaseModel)


class ExtractionError(Exception):
    """The model could not be reached or did not return a usable answer."""


class KeyNotSet(ExtractionError):
    """No key, address or model is set, so no call can be made."""


class RateLimited(Exception):
    """The provider kept answering 429."""

    def __init__(self, wait_seconds: float) -> None:
        super().__init__(f"rate limited; wait {wait_seconds:.0f} seconds")
        self.wait_seconds = wait_seconds


class _InvalidOutput(Exception):
    """A reply that is worth one retry. The message is sent back to the model only."""


class ExtractionClient(Protocol):
    model: str
    reasoning_effort: str | None

    def complete(self, system_prompt: str, user_message: str, output_model: type[Output]) -> Output: ...


def _retry_after(response: httpx.Response) -> float:
    try:
        seconds = float(response.headers.get("retry-after", ""))
    except ValueError:
        return DEFAULT_RETRY_AFTER
    return seconds if math.isfinite(seconds) and seconds >= 0 else DEFAULT_RETRY_AFTER


def _api_error(response: httpx.Response) -> tuple[str, str]:
    """(code, message) from an error body, or two empty strings."""
    try:
        error = response.json()["error"]
        return str(error.get("code") or ""), str(error.get("message") or "")
    except (ValueError, KeyError, TypeError, AttributeError):
        return "", ""


def _rejects_strict_mode(code: str, message: str) -> bool:
    if code == "json_validate_failed":  # the mode works; this one generation failed
        return False
    return any(word in message.lower() for word in ("response_format", "json_schema", "strict", "schema"))


def _describe(error: ValidationError) -> str:
    # Locations and messages only, without the rejected input.
    return "; ".join(
        f"{'.'.join(map(str, item['loc'])) or 'reply'}: {item['msg']}" for item in error.errors()[:5]
    )[:500]


class LLMClient:
    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        model: str,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        timeout: float = TIMEOUT_SECONDS,
        reasoning_effort: str | None = None,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self.model = model
        self._transport = transport
        self._sleep = sleep
        self.timeout = timeout
        self.json_mode = "json_schema"  # becomes "json_object" if strict mode is rejected
        self.requests_sent = 0
        # Running totals, read by the eval.
        self.tokens_used = 0
        self.rate_limit_waits = 0
        self.reasoning_effort = reasoning_effort  # not sent when None
        self.reasoning_effort_rejected = False

    @property
    def configured(self) -> bool:
        return bool(self._api_key and self._base_url and self.model)

    def complete(self, system_prompt: str, user_message: str, output_model: type[Output]) -> Output:
        """One JSON reply that matches `output_model`. Invalid output is retried once.

        Raises ExtractionError or RateLimited.
        """
        if not self.configured:
            raise KeyNotSet("LLM is not configured: set LLM_API_KEY, LLM_BASE_URL and LLM_MODEL")

        problem: str | None = None
        for _attempt in range(2):
            try:
                content = self._ask(system_prompt, user_message, output_model, problem)
                return output_model.model_validate_json(content)
            except _InvalidOutput as exc:
                problem = str(exc)
            except ValidationError as exc:
                problem = _describe(exc)
            logger.warning("LLM reply was not valid (attempt %d of 2)", _attempt + 1)
        # Raised outside the except blocks so no reply text is chained to it.
        raise ExtractionError("LLM did not return valid JSON after one retry")

    def _body(
        self, system_prompt: str, user_message: str, output_model: type[BaseModel], problem: str | None
    ) -> dict:
        schema = output_model.model_json_schema()
        if self.json_mode == "json_schema":
            response_format = {
                "type": "json_schema",
                "json_schema": {"name": output_model.__name__, "strict": True, "schema": schema},
            }
        else:
            response_format = {"type": "json_object"}
            system_prompt = f"{system_prompt}\nThe JSON must match this JSON schema:\n{json.dumps(schema)}"
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ]
        if problem:
            messages.append(
                {
                    "role": "user",
                    "content": f"Your previous reply was invalid: {problem}\nReturn only JSON that matches the schema.",
                }
            )
        body = {
            "model": self.model,
            "temperature": 0,
            "messages": messages,
            "response_format": response_format,
        }
        if self.reasoning_effort:
            body["reasoning_effort"] = self.reasoning_effort
        return body

    def _ask(
        self, system_prompt: str, user_message: str, output_model: type[BaseModel], problem: str | None
    ) -> str:
        while True:
            response = self._send(self._body(system_prompt, user_message, output_model, problem))
            if response.status_code != 400 or not self._drop_rejected_setting(response):
                break
        if not response.is_success:
            code, message = _api_error(response)
            if code == "json_validate_failed":
                raise _InvalidOutput(message[:300])
            raise ExtractionError(f"LLM request failed with HTTP {response.status_code}")

        try:
            data = response.json()
            usage = data.get("usage") or {}
            logger.info(
                "LLM usage: prompt_tokens=%s completion_tokens=%s",
                usage.get("prompt_tokens"),
                usage.get("completion_tokens"),
            )
            self.tokens_used += int(usage.get("prompt_tokens") or 0) + int(usage.get("completion_tokens") or 0)
            content = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            content = None
        if not isinstance(content, str):
            raise _InvalidOutput("the reply had no content")
        return content

    def _drop_rejected_setting(self, response: httpx.Response) -> bool:
        """Turn off an optional setting that the API named in a 400. True means send again.

        Each setting can only be turned off once, so this cannot loop.
        """
        code, message = _api_error(response)
        # Checked first: such a message can also mention the response format.
        if self.reasoning_effort and "reasoning_effort" in message.lower():
            logger.warning("reasoning_effort was rejected by the API; sending without it")
            self.reasoning_effort = None
            self.reasoning_effort_rejected = True
            return True
        if self.json_mode == "json_schema" and _rejects_strict_mode(code, message):
            logger.warning("strict json_schema was rejected; falling back to json_object")
            self.json_mode = "json_object"
            return True
        return False

    def _send(self, body: dict) -> httpx.Response:
        """POST with the 429 and 5xx retry rules."""
        rate_limited = server_errors = 0
        while True:
            response = self._post(body)
            if response.status_code == 429:
                rate_limited += 1
                wait = _retry_after(response)
                if rate_limited >= MAX_RATE_LIMIT_TRIES:
                    raise RateLimited(wait)
                logger.warning("rate limited by the LLM service (try %d)", rate_limited)
                self.rate_limit_waits += 1
                self._sleep(min(wait, MAX_RATE_LIMIT_WAIT))
            elif response.status_code >= 500:
                server_errors += 1
                if server_errors > 1:
                    raise ExtractionError(f"LLM service error: HTTP {response.status_code}")
            else:
                return response

    def _post(self, body: dict) -> httpx.Response:
        failure = None
        try:
            with httpx.Client(transport=self._transport, timeout=self.timeout) as http:
                self.requests_sent += 1
                return http.post(
                    f"{self._base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {self._api_key}"},
                    json=body,
                )
        except (httpx.HTTPError, httpx.InvalidURL) as exc:
            failure = type(exc).__name__
        raise ExtractionError(f"could not reach the LLM service ({failure})")


def get_llm_client() -> ExtractionClient:
    """FastAPI dependency. Tests override it with a fake."""
    settings = get_settings()
    return LLMClient(
        api_key=settings.LLM_API_KEY,
        base_url=settings.LLM_BASE_URL,
        model=settings.LLM_MODEL,
        reasoning_effort=settings.LLM_REASONING_EFFORT or None,
    )
