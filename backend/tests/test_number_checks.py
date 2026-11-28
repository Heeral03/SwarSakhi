"""P6 part A: unit and range checks. Flag only. The limits here are the tests' own."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.extraction import extract
from app.services.number_checks import number_warnings
from app.services.rules import field_specs, load_rules

UNIT = "unit_mismatch"
RANGE = "number_out_of_range"


@pytest.fixture
def checked(rules):
    """Rules with test settings, so the tests do not depend on the values in hbnc.yaml."""
    settings = {
        "baby_weight": {"conflict_unit_words": ["gram", "grams", "gm", "g", "ग्राम", "ग्रा"], "plausible_range": [0.5, 8]},
        "baby_temperature": {
            "conflict_unit_words": ["celsius", "centigrade", "c", "सेल्सियस", "डिग्री सेल्सियस"],
            "plausible_range": [90, 108],
        },
    }
    for field in rules["fields"]:
        field.update(settings.get(field["id"], {}))
    return rules


def spec(rules, key):
    return next(s for s in field_specs(rules) if s.id == key)


@pytest.mark.parametrize(
    ("key", "words", "number", "expected"),
    [
        ("baby_weight", "vajan 2800 gram", "2800", [UNIT, RANGE]),
        ("baby_weight", "vajan 2800g", "2800", [UNIT, RANGE]),
        ("baby_weight", "वजन २८०० ग्राम", "2800", [UNIT, RANGE]),
        ("baby_weight", "वजन २८०० ग्रा.", "2800", [UNIT, RANGE]),
        ("baby_weight", "vajan 3 GM", "3", [UNIT]),
        ("baby_weight", "vajan 2.9 kg", "2.9", []),
        ("baby_weight", "vajan 2.9kg", "2.9", []),
        ("baby_weight", "vajan 0.5", "0.5", []),
        ("baby_weight", "vajan 8", "8", []),
        ("baby_weight", "vajan 8.1", "8.1", [RANGE]),
        ("baby_weight", "vajan 0.4", "0.4", [RANGE]),
        ("baby_temperature", "temperature 37 celsius", "37", [UNIT, RANGE]),
        ("baby_temperature", "temp 98 °C", "98", [UNIT]),
        ("baby_temperature", "temp 98℃", "98", [UNIT]),
        ("baby_temperature", "तापमान 98 डिग्री सेल्सियस", "98", [UNIT]),
        ("baby_temperature", "temperature 98.6", "98.6", []),
        ("baby_temperature", "temperature 98.6 degree fahrenheit", "98.6", []),
        ("baby_temperature", "temperature 986", "986", [RANGE]),
        ("baby_temperature", "1.2.3", "1.2.3", [RANGE]),
        ("baby_temperature", "bukhar nahi", None, []),
        ("cord", "2800 gram", "2800", []),
    ],
)
def test_number_warnings(checked, key, words, number, expected) -> None:
    assert number_warnings(spec(checked, key), words, number) == expected


def result_for(fake_client, rules, quote, recap):
    result = extract(recap, 14, fake_client({"baby_weight": quote}), rules)
    field = next(f for f in result.fields if f.id == "baby_weight")
    return field, [(g.field_key, g.kind) for g in result.gaps if g.field_key == "baby_weight"]


def test_extraction_flags_without_changing_the_number(checked, fake_client) -> None:
    field, gaps = result_for(fake_client, checked, "vajan 2800 gram", "bachche ka vajan 2800 gram hai")
    assert (field.status, field.value, field.quote) == ("verified_exact", "2800", "vajan 2800 gram")
    assert field.warnings == [UNIT, RANGE]
    assert gaps == [("baby_weight", "needs_check")]


def test_a_normal_weight_gets_nothing(checked, fake_client) -> None:
    field, gaps = result_for(fake_client, checked, "vajan 2.9 kg", "vajan 2.9 kg hai")
    assert (field.warnings, gaps) == ([], [])


def test_a_cleared_quote_gets_no_number_warnings(checked, fake_client) -> None:
    field, _ = result_for(fake_client, checked, "vajan 2800 gram", "naal sookhi hai")
    assert (field.status, field.warnings) == ("cleared", [])


@pytest.mark.parametrize(
    "bad",
    [
        {"conflict_unit_words": "gram"},
        {"conflict_unit_words": [True]},
        {"conflict_unit_words": [""]},
        {"plausible_range": [8, 0.5]},
        {"plausible_range": [1]},
        {"plausible_range": ["1", "2"]},
        {"plausible_range": [True, 2]},
    ],
)
def test_bad_settings_raise(rules, bad) -> None:
    next(f for f in rules["fields"] if f["id"] == "baby_weight").update(bad)
    with pytest.raises(ValueError):
        field_specs(rules)


def test_check_settings_on_a_text_field_raise(rules) -> None:
    next(f for f in rules["fields"] if f["id"] == "cord")["plausible_range"] = [1, 2]
    with pytest.raises(ValueError):
        field_specs(rules)


def test_every_number_field_in_the_real_rules_has_both_checks() -> None:
    # A configuration check only. No values are asserted.
    numbers = [s for s in field_specs(load_rules()) if s.kind == "number"]
    assert numbers and all(s.conflict_unit_words and s.plausible_range for s in numbers)


@pytest.mark.usefixtures("signed_in")
@pytest.mark.parametrize(
    ("text", "field_id", "checks"),
    [
        ("2800 gram", "baby_weight", {"2800": [UNIT, RANGE]}),
        ("2.9 kg", "baby_weight", {"2.9": []}),
        ("2.8 nahi 2800", "baby_weight", {"2.8": [], "2800": [RANGE]}),
        ("37 celsius", "baby_temperature", {"37": [UNIT, RANGE]}),
        ("98.6", "baby_temperature", {"98.6": []}),
        ("2800 gram", None, {"2800": []}),
    ],
)
def test_parse_endpoint_reports_the_checks_for_the_field(text, field_id, checks) -> None:
    body = {"text": text} | ({"field_id": field_id} if field_id else {})
    response = TestClient(app).post("/api/numbers/parse", json=body)
    assert response.json() == {"numbers": list(checks), "checks": checks}


@pytest.mark.usefixtures("signed_in")
def test_parse_endpoint_rejects_an_unknown_field() -> None:
    assert TestClient(app).post("/api/numbers/parse", json={"text": "1", "field_id": "x"}).status_code == 422
