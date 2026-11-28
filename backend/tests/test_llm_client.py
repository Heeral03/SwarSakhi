"""LLMClient against a fake HTTP transport. No network."""

import json
import logging

import httpx
import pytest

from app.config import get_settings
from app.schemas import build_llm_output_model
from app.services.llm_client import ExtractionError, LLMClient, RateLimited, get_llm_client

RECAP_MARKER = "bahut-khaas-recap-shabd"


@pytest.fixture
def output_model(rules):
    return build_llm_output_model(rules)


@pytest.fixture
def good(output_model) -> str:
    return json.dumps({key: {"quote": None, "polarity": None} for key in output_model.model_fields})


def ok(content: str) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "choices": [{"message": {"content": content}}],
            "usage": {"prompt_tokens": 11, "completion_tokens": 7},
        },
    )


def error(status: int, message: str = "x", code: str | None = None, **headers) -> httpx.Response:
    return httpx.Response(status, json={"error": {"message": message, "code": code}}, headers=headers)


class Script:
    """Replies with each queued response in turn and records the requests."""

    def __init__(self, *responses) -> None:
        self.responses = list(responses)
        self.requests: list[httpx.Request] = []
        self.sleeps: list[float] = []

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    def body(self, index: int) -> dict:
        return json.loads(self.requests[index].content)

    def client(self) -> LLMClient:
        return LLMClient(
            api_key="test-key-not-real",
            base_url="https://llm.test/v1/",
            model="test-model",
            transport=httpx.MockTransport(self.handle),
            sleep=self.sleeps.append,
        )


def call(client, output_model):
    return client.complete("system text", f"user {RECAP_MARKER}", output_model)


def test_request_shape_and_strict_mode(good, output_model) -> None:
    script = Script(ok(good))
    client = script.client()
    call(client, output_model)
    request, body = script.requests[0], script.body(0)
    assert str(request.url) == "https://llm.test/v1/chat/completions"
    assert request.headers["authorization"] == "Bearer test-key-not-real"
    assert (body["model"], body["temperature"]) == ("test-model", 0)
    assert body["response_format"]["type"] == "json_schema"
    assert body["response_format"]["json_schema"]["strict"] is True
    assert client.json_mode == "json_schema"
    assert client.timeout == 30


def test_falls_back_to_json_object_when_strict_is_rejected(good, output_model) -> None:
    script = Script(error(400, "response_format json_schema is not supported by this model"), ok(good), ok(good))
    client = script.client()
    call(client, output_model)
    assert script.body(1)["response_format"] == {"type": "json_object"}
    assert "JSON schema" in script.body(1)["messages"][0]["content"]
    assert client.json_mode == "json_object"
    call(client, output_model)  # the client remembers
    assert script.body(2)["response_format"] == {"type": "json_object"}


def test_unrelated_400_does_not_fall_back(output_model) -> None:
    script = Script(error(400, "model not found"))
    with pytest.raises(ExtractionError):
        call(script.client(), output_model)
    assert len(script.requests) == 1


@pytest.mark.parametrize(
    "bad",
    [ok("not json"), ok("{}"), error(400, "Failed to generate JSON", code="json_validate_failed"), httpx.Response(200, json={})],
    ids=["not-json", "wrong-shape", "groq-json-validate-failed", "no-choices"],
)
def test_invalid_once_then_valid(good, output_model, bad) -> None:
    script = Script(bad, ok(good))
    client = script.client()
    call(client, output_model)
    assert len(script.requests) == 2
    assert "previous reply was invalid" in script.body(1)["messages"][-1]["content"]
    assert client.json_mode == "json_schema"


def test_invalid_twice_raises(output_model) -> None:
    script = Script(ok("nope"), ok("still nope"))
    with pytest.raises(ExtractionError):
        call(script.client(), output_model)
    assert len(script.requests) == 2


def test_a_value_from_the_model_is_rejected(good, output_model) -> None:
    reply = json.loads(good)
    reply["cord"]["value"] = "invented"
    script = Script(ok(json.dumps(reply)), ok(json.dumps(reply)))
    with pytest.raises(ExtractionError):
        call(script.client(), output_model)


def test_429_then_success_waits_for_retry_after(good, output_model) -> None:
    script = Script(error(429, **{"retry-after": "7"}), ok(good))
    call(script.client(), output_model)
    assert script.sleeps == [7]


def test_429_three_times_raises_and_caps_each_wait(output_model) -> None:
    script = Script(*[error(429, **{"retry-after": "120"}) for _ in range(3)])
    with pytest.raises(RateLimited) as raised:
        call(script.client(), output_model)
    assert len(script.requests) == 3
    assert script.sleeps == [30, 30]
    assert raised.value.wait_seconds == 120


@pytest.mark.parametrize("header", [{}, {"retry-after": "soon"}, {"retry-after": "-4"}, {"retry-after": "nan"}])
def test_429_with_unusable_retry_after_uses_a_default(good, output_model, header) -> None:
    script = Script(error(429, **header), ok(good))
    call(script.client(), output_model)
    assert script.sleeps == [5]


def test_5xx_retries_once(good, output_model) -> None:
    script = Script(error(503), ok(good))
    call(script.client(), output_model)
    assert len(script.requests) == 2


def test_5xx_twice_raises(output_model) -> None:
    script = Script(error(500), error(502))
    with pytest.raises(ExtractionError):
        call(script.client(), output_model)
    assert len(script.requests) == 2


@pytest.mark.parametrize("failure", [error(401), httpx.ReadTimeout("slow"), httpx.ConnectError("down")])
def test_other_failures_raise_extraction_error(output_model, failure) -> None:
    with pytest.raises(ExtractionError):
        call(Script(failure).client(), output_model)


@pytest.mark.parametrize("missing", ["api_key", "base_url", "model"])
def test_missing_configuration_raises(output_model, missing) -> None:
    kwargs = {"api_key": "k", "base_url": "https://llm.test/v1", "model": "m", missing: ""}
    with pytest.raises(ExtractionError, match="not configured"):
        call(LLMClient(**kwargs), output_model)


def test_logs_token_usage_and_never_the_recap_or_key(good, output_model, caplog) -> None:
    echo = error(400, f"failed_generation: {RECAP_MARKER}", code="json_validate_failed")
    wrong = ok(json.dumps({"cord": RECAP_MARKER}))
    with caplog.at_level(logging.DEBUG):
        call(Script(ok(good)).client(), output_model)
        with pytest.raises(ExtractionError) as raised:
            call(Script(echo, wrong).client(), output_model)
    assert "prompt_tokens=11" in caplog.text and "completion_tokens=7" in caplog.text
    assert RECAP_MARKER not in caplog.text
    assert "test-key-not-real" not in caplog.text
    assert RECAP_MARKER not in str(raised.value)
    assert raised.value.__cause__ is None
    assert raised.value.__suppress_context__ or raised.value.__context__ is None


def test_client_repr_hides_the_key() -> None:
    client = LLMClient(api_key="test-key-not-real", base_url="https://llm.test/v1", model="m")
    assert "test-key-not-real" not in repr(client)


# --- reasoning effort ---


def with_effort(script: Script) -> LLMClient:
    client = script.client()
    client.reasoning_effort = "low"
    return client


def test_reasoning_effort_is_sent_only_when_set(good, output_model) -> None:
    script = Script(ok(good), ok(good))
    call(script.client(), output_model)
    call(with_effort(script), output_model)
    assert "reasoning_effort" not in script.body(0)
    assert script.body(1)["reasoning_effort"] == "low"


def test_rejected_reasoning_effort_is_dropped_and_reported(good, output_model, caplog) -> None:
    script = Script(error(400, "property 'reasoning_effort' is unsupported"), ok(good))
    client = with_effort(script)
    with caplog.at_level(logging.WARNING):
        call(client, output_model)
    assert "reasoning_effort" not in script.body(1)
    assert script.body(1)["response_format"]["type"] == "json_schema"  # strict mode is kept
    assert client.reasoning_effort_rejected is True
    assert "reasoning_effort was rejected" in caplog.text


def test_both_settings_can_be_rejected_in_turn(good, output_model) -> None:
    script = Script(
        error(400, "reasoning_effort is not supported with this response_format"),
        error(400, "response_format json_schema is not supported"),
        ok(good),
    )
    client = with_effort(script)
    call(client, output_model)
    assert client.json_mode == "json_object"
    assert len(script.requests) == 3


def test_dependency_reads_reasoning_effort_from_settings(monkeypatch) -> None:
    assert get_llm_client().reasoning_effort == "low"
    monkeypatch.setattr(get_settings(), "LLM_REASONING_EFFORT", "")
    assert get_llm_client().reasoning_effort is None


def test_client_counts_tokens_and_rate_limit_waits(good, output_model) -> None:
    script = Script(error(429, **{"retry-after": "1"}), ok("not json"), ok(good))
    client = script.client()
    call(client, output_model)
    assert (client.tokens_used, client.rate_limit_waits) == (36, 1)  # both replies, 18 each
