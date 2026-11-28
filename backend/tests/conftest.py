"""Shared fixtures. Tests use these made-up rules, never the real rules/hbnc.yaml."""

from collections.abc import Callable

import httpx
import pytest

from sqlmodel import create_engine
from sqlmodel.pool import StaticPool

from app.config import get_settings
from app.db import create_db_and_tables
from app.main import app
from app.models import Asha
from app.routers.deps import current_asha
from app.schemas import ExtractedField, HBNCExtraction


@pytest.fixture(autouse=True)
def isolate_database(monkeypatch):
    """No test may open the developer's real database, even one that forgets to override
    get_session. (Without this the extraction tests used up the real daily LLM limit.)"""
    throwaway = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    create_db_and_tables(throwaway)
    monkeypatch.setattr("app.db.engine", throwaway)
    monkeypatch.setattr("app.main.engine", throwaway)
    return throwaway


@pytest.fixture(autouse=True)
def isolate_llm(monkeypatch, tmp_path):
    """No real network, no real API key, and a throwaway cache for every test."""

    def _blocked(*_args, **_kwargs):
        raise AssertionError("tests must not use the real network")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", _blocked)
    settings = get_settings()
    monkeypatch.setattr(settings, "LLM_API_KEY", "test-key-not-real")
    monkeypatch.setattr(settings, "LLM_BASE_URL", "https://llm.test/v1")
    monkeypatch.setattr(settings, "LLM_MODEL", "test-model")
    monkeypatch.setattr(settings, "LLM_CACHE", False)
    monkeypatch.setattr(settings, "LLM_REASONING_EFFORT", "low")
    monkeypatch.setattr(settings, "SESSION_SECRET", "test-secret-not-real-" * 2)
    monkeypatch.setattr("app.services.llm_cache.CACHE_DIR", tmp_path / "llm-cache")


TEST_ASHA_ID = 1


def sign_in() -> None:
    """For tests of other things: skip the real login. test_auth.py uses real sessions."""
    app.dependency_overrides[current_asha] = lambda: Asha(
        id=TEST_ASHA_ID, name="Test ASHA", village_or_ward="V", pin_hash="unused"
    )


@pytest.fixture
def signed_in():
    sign_in()
    yield
    app.dependency_overrides.pop(current_asha, None)


class FakeClient:
    """Stands in for LLMClient. Returns the given quotes and records every call."""

    model = "fake-model"
    reasoning_effort = None

    def __init__(self, answers: dict | None = None, error: Exception | None = None) -> None:
        self.answers = answers or {}
        self.error = error
        self.calls: list[tuple[str, str]] = []

    def complete(self, system_prompt, user_message, output_model):
        self.calls.append((system_prompt, user_message))
        if self.error:
            raise self.error
        reply = {}
        for key in output_model.model_fields:
            answer = self.answers.get(key)
            quote, polarity = answer if isinstance(answer, tuple) else (answer, None)
            reply[key] = {"quote": quote, "polarity": polarity}
        return output_model.model_validate(reply)


@pytest.fixture
def fake_client():
    return FakeClient


@pytest.fixture
def rules() -> dict:
    return {
        # A subset of the form fields, with made-up labels.
        "fields": [
            {"id": "feeding", "label": "Test feeding", "kind": "text"},
            {"id": "cord", "label": "Test cord", "kind": "text"},
            {"id": "baby_weight", "label": "Test weight", "kind": "number"},
            {"id": "baby_temperature", "label": "Test temperature", "kind": "number"},
            {"id": "baby_danger_signs", "label": "Test danger", "kind": "text"},
            {"id": "mother_bleeding", "label": "Test bleeding", "kind": "text"},
        ],
        "visit_days": {
            "institutional": [3, 7, 14, 21],
            "home": [1, 3, 7, 14, 21],
        },
        "day_offset": 0,
        "required_fields": ["feeding", "cord"],
        "required_by_visit_day": {"baby_weight": [3, 7]},
        "negation_words": ["nahi", "nai", "na", "no", "not", "Without", "नहीं", "ना", "मत"],
        "negation_window": 3,
        "clause_breaks": ["aur", "lekin", "par", "but", "and", "और", "लेकिन", "पर"],
        "clause_fillers": ["haan", "हां", "हाँ"],
        "polarity_fields": ["baby_danger_signs", "mother_bleeding"],
        "danger_sign_hints": [
            {"label": "test sign one", "spoken": ["test form ek", "टेस्ट रूप एक"]},
            {"label": "test sign two", "spoken": ["test form do", "टेस्ट रूप दो"]},
        ],
    }


@pytest.fixture
def make_extraction() -> Callable[..., HBNCExtraction]:
    """make_extraction(feeding=("value", "quote"), cord=("value", None))"""

    def _make(**fields: tuple[str | None, str | None]) -> HBNCExtraction:
        unknown = set(fields) - set(HBNCExtraction.model_fields)
        if unknown:
            raise KeyError(f"unknown field(s): {sorted(unknown)}")
        return HBNCExtraction(
            **{key: ExtractedField(value=value, quote=quote) for key, (value, quote) in fields.items()}
        )

    return _make
