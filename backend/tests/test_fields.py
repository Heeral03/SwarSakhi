"""The form's field list has one source: `fields` in the rules."""

import pytest

from app.schemas import FIELD_KEYS, HBNCExtraction, VerifiedExtraction, build_llm_output_model
from app.services.rules import field_specs, load_rules


def test_models_are_built_from_the_real_rules_field_list() -> None:
    ids = tuple(spec.id for spec in field_specs(load_rules()))
    assert FIELD_KEYS == ids
    assert tuple(HBNCExtraction.model_fields) == ids
    assert tuple(VerifiedExtraction.model_fields) == ids


def test_llm_output_has_one_quote_only_entry_per_rules_field(rules) -> None:
    schema = build_llm_output_model(rules).model_json_schema()
    ids = [f["id"] for f in rules["fields"]]
    assert list(schema["properties"]) == ids
    # Strict JSON schema: everything required, nothing extra.
    assert schema["required"] == ids
    assert schema["additionalProperties"] is False
    field = schema["$defs"]["LLMField"]
    assert set(field["properties"]) == {"quote", "polarity"}
    assert set(field["required"]) == {"quote", "polarity"}
    assert field["additionalProperties"] is False


@pytest.mark.parametrize(
    "bad",
    [
        [{"id": "not_a_form_field", "label": "x", "kind": "text"}],
        [{"id": "cord", "label": "x", "kind": "date"}],
        [{"id": "cord", "label": "", "kind": "text"}],
        [{"id": "cord", "label": "x", "kind": "text"}] * 2,
        [],
    ],
)
def test_bad_field_list_raises(rules, bad) -> None:
    rules["fields"] = bad
    with pytest.raises(ValueError):
        build_llm_output_model(rules)
