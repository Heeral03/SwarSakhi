"""P3D part A: danger-sign hints go from the rules into the prompt. Fake client only."""

import copy
import re

import pytest

from app.config import get_settings
from app.services import llm_cache
from app.services.extraction import PROMPT_PATH, build_system_prompt, extract
from app.services.rules import load_rules

INTRO = "Danger signs are the signs in this list."
ENDING = "If unsure, return null. Do not diagnose and do not advise."


def field_block(prompt: str, field_id: str) -> str:
    """The field's line and the indented lines under it."""
    found = re.search(rf"^- {field_id} \(.*(?:\n  .*)*", prompt, re.M)
    assert found, field_id
    return found[0]


@pytest.mark.parametrize("real", [False, True])
def test_the_prompt_holds_every_hint_label_and_spoken_form(rules, real) -> None:
    used = load_rules() if real else rules
    block = field_block(build_system_prompt(used), "baby_danger_signs")
    assert INTRO in block and ENDING in block
    for hint in used["danger_sign_hints"]:
        assert hint["label"] in block
        assert all(form in block for form in hint["spoken"])


def test_the_section_appears_only_for_the_danger_sign_field(rules) -> None:
    prompt = build_system_prompt(rules)
    assert prompt.count(INTRO) == 1
    rest = prompt.replace(field_block(prompt, "baby_danger_signs"), "")
    assert INTRO not in rest and "test sign one" not in rest and "test form ek" not in rest


def test_the_section_tells_the_model_when_to_use_the_field(rules) -> None:
    block = field_block(build_system_prompt(rules), "baby_danger_signs")
    assert "quote that sentence, polarity present" in block
    assert "quote that sentence, polarity absent" in block
    assert "Do not decide that something is a danger sign when it is not in the list." in block


def test_the_hints_are_not_typed_in_the_prompt_file() -> None:
    template = PROMPT_PATH.read_text(encoding="utf-8")
    assert INTRO not in template
    for hint in load_rules()["danger_sign_hints"]:
        assert hint["label"] not in template
        assert not any(form in template for form in hint["spoken"])


def test_changing_the_hints_changes_the_prompt_and_the_cache_key(rules) -> None:
    changed = copy.deepcopy(rules)
    changed["danger_sign_hints"][0]["spoken"].append("test form naya")
    before, after = build_system_prompt(rules), build_system_prompt(changed)
    assert before != after and "test form naya" in after

    def key(used, prompt):
        return llm_cache.cache_key(model="m", prompt=prompt, rules=used, recap_text="r", visit_day=3,
                                   reasoning_effort="low")

    assert key(rules, before) != key(changed, after)


def test_changed_hints_do_not_use_the_old_cached_reply(rules, fake_client, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "LLM_CACHE", True)
    client = fake_client({})
    extract("sab theek hai", 3, client, rules)
    changed = copy.deepcopy(rules)
    changed["danger_sign_hints"][1]["label"] = "test sign changed"
    extract("sab theek hai", 3, client, changed)
    assert len(client.calls) == 2
    assert "test sign changed" in client.calls[1][0]


def test_missing_hints_stop_with_a_clear_error(rules) -> None:
    del rules["danger_sign_hints"]
    with pytest.raises(KeyError, match="danger_sign_hints is missing"):
        build_system_prompt(rules)


@pytest.mark.parametrize(
    "bad",
    [
        None, "saans tez", {"label": "x", "spoken": ["y"]}, [], ["saans tez"],
        [{"label": "x"}], [{"spoken": ["y"]}], [{"label": " ", "spoken": ["y"]}],
        [{"label": "x", "spoken": []}], [{"label": "x", "spoken": "y"}], [{"label": "x", "spoken": [False]}],
        [{"label": "x", "spoken": ["y"], "limit": 3}],
    ],
)
def test_bad_hints_stop_with_a_clear_error(rules, bad) -> None:
    rules["danger_sign_hints"] = bad
    with pytest.raises(ValueError, match="danger_sign_hints"):
        build_system_prompt(rules)


def test_real_hints_have_both_scripts_and_no_numbers() -> None:
    for hint in load_rules()["danger_sign_hints"]:
        forms = hint["spoken"]
        assert any(re.search(r"[A-Za-z]", f) for f in forms), hint["label"]
        assert any(re.search(r"[ऀ-ॿ]", f) for f in forms), hint["label"]
        assert not any(char.isdecimal() for text in [hint["label"], *forms] for char in text)
