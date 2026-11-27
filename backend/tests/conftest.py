"""Shared fixtures. Tests use these made-up rules, never the real rules/hbnc.yaml."""

from collections.abc import Callable

import pytest

from app.schemas import ExtractedField, HBNCExtraction


@pytest.fixture
def rules() -> dict:
    return {
        "visit_days": {
            "institutional": [3, 7, 14, 21],
            "home": [1, 3, 7, 14, 21],
        },
        "day_offset": 0,
        "required_fields": ["feeding", "cord"],
        "required_by_visit_day": {"baby_weight": [3, 7]},
        "negation_words": ["nahi", "nai", "na", "no", "not", "Without", "नहीं", "ना", "मत"],
        "negation_window": 3,
        "polarity_fields": ["baby_danger_signs", "mother_bleeding"],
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
