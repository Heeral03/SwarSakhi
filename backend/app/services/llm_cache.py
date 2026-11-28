"""On-disk cache of validated LLM replies, so repeated runs do not spend API quota.

A cached file holds the model's quotes, which are words from the recap. Mock data only.
"""

import hashlib
import json
import logging
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from app.services.rules import Rules

logger = logging.getLogger(__name__)

CACHE_DIR = Path(__file__).resolve().parents[2] / ".cache" / "llm"

Output = TypeVar("Output", bound=BaseModel)


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def rules_hash(rules: Rules) -> str:
    """Identifies the rules actually in use."""
    return _sha256(json.dumps(rules, sort_keys=True, ensure_ascii=False, default=str))


def cache_key(
    *,
    model: str,
    prompt: str,
    rules: Rules,
    recap_text: str,
    visit_day: int,
    reasoning_effort: str | None,
) -> str:
    # Hashes the rules actually in use. They are loaded once, so the file on disk may be newer.
    # A JSON list keeps the parts apart, so text cannot slide from one into the next.
    parts = [model, prompt, rules_hash(rules), recap_text, visit_day, reasoning_effort]
    return _sha256(json.dumps(parts, ensure_ascii=False))


def read(key: str, output_model: type[Output]) -> Output | None:
    try:
        return output_model.model_validate_json((CACHE_DIR / f"{key}.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError, ValidationError):
        logger.warning("ignoring an unreadable LLM cache file")
        return None


def write(key: str, output: BaseModel) -> None:
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        temporary = CACHE_DIR / f"{key}.tmp"
        temporary.write_text(output.model_dump_json(), encoding="utf-8")
        temporary.replace(CACHE_DIR / f"{key}.json")
    except OSError:
        logger.warning("could not write the LLM cache")
