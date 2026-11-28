"""P6 part B: copy blocks and follow-ups. Code only."""

import copy

import pytest
from sqlmodel import select

from app.models import Visit, VisitField
from app.services.confirm import TAP_ONLY_WARNINGS
from app.services.extraction import extract
from app.services.llm_client import LLMClient, get_llm_client
from app.services.output_blocks import build_blocks
from app.services.rules import field_specs, load_rules
from tests.test_confirm import (  # noqa: F401  (fixtures)
    QUOTES, RECAP, TODAY, ai, body, change, client, engine, field_body, home, post, problems,
    session, untouched,
)


@pytest.fixture
def out_rules(rules):
    """Made-up labels and words, so the tests do not depend on hbnc.yaml."""
    for field in rules["fields"]:
        field["label_hi"] = "HI " + field["id"]
        if field["id"] == "baby_weight":
            field["unit"] = "kg"
    rules["copy_blocks"] = [
        {"label": "One", "label_hi": "HI One", "fields": ["baby_weight", "cord", "feeding"]},
        {"label": "Two", "label_hi": "HI Two", "fields": ["mother_bleeding", "baby_danger_signs", "baby_temperature"]},
    ]
    rules["output_words"] = {
        "en": {"present": "Yes-w", "absent": "No-w", "unknown": "Unknown-w", "not_taken": "skip-w", "chosen": "chose-w"},
        "hi": {"present": "HI-yes", "absent": "HI-no", "unknown": "HI-unknown", "not_taken": "HI-skip", "chosen": "HI-chose"},
    }
    return rules


def row(key, value=None, number=None, polarity=None, source="ai_verified") -> VisitField:
    return VisitField(visit_id=1, field_key=key, value=value, number=number, polarity=polarity, source=source)


ROWS = {
    "baby_weight": row("baby_weight", "2.8", "2.8"),
    "cord": row("cord", "Naal sookhi hai.\n  Theek."),
    "mother_bleeding": row("mother_bleeding", "bleeding nahi hai", polarity="absent"),
    "baby_danger_signs": row("baby_danger_signs", source="skipped"),
    "feeding": row("feeding"),
}


def test_block_order_titles_and_lines_follow_the_rules(out_rules) -> None:
    blocks = build_blocks(ROWS, out_rules)
    assert [b.title for b in blocks] == ["One", "Two"]
    assert blocks[0].lines == [
        "Test weight: 2.8 kg",
        "Test cord: Naal sookhi hai. Theek.",  # one line per field
        "Test feeding: -",
    ]
    assert blocks[1].lines == ["Test bleeding: No-w (bleeding nahi hai)", "Test danger: skip-w", "Test temperature: -"]
    assert blocks[0].text == "\n".join(blocks[0].lines)


def test_hindi_labels_and_words_come_from_the_rules(out_rules) -> None:
    blocks = build_blocks(ROWS, out_rules, "hi")
    assert blocks[1].title == "HI Two"
    assert blocks[1].lines[:2] == ["HI mother_bleeding: HI-no (bleeding nahi hai)", "HI baby_danger_signs: HI-skip"]


@pytest.mark.parametrize(
    ("saved", "shown"),
    [
        # Her words are printed when they agree with the answer.
        (row("mother_bleeding", "bleeding zyada hai.", polarity="present"), "Yes-w (bleeding zyada hai)"),
        (row("mother_bleeding", "Maa ko zyada bleeding nahi hai।", polarity="absent"),
         "No-w (Maa ko zyada bleeding nahi hai)"),
        # They are left out when they say the opposite, or when there are none.
        (row("mother_bleeding", "bleeding nahi hai", polarity="present", source="typed_edit"), "Yes-w (chose-w)"),
        (row("mother_bleeding", "bleeding zyada hai", polarity="absent", source="typed_edit"), "No-w (chose-w)"),
        (row("mother_bleeding", None, polarity="present", source="dictated_fix"), "Yes-w (chose-w)"),
        (row("mother_bleeding", "maa ko bleeding", polarity=None), "maa ko bleeding"),
        (row("mother_bleeding"), "-"),
        (row("mother_bleeding", source="skipped"), "skip-w"),
    ],
)
def test_yes_no_values(out_rules, saved, shown) -> None:
    assert build_blocks({"mother_bleeding": saved}, out_rules)[1].lines[0] == f"Test bleeding: {shown}"


def test_number_without_a_number_is_a_dash(out_rules) -> None:
    blocks = build_blocks({"baby_weight": row("baby_weight", "dhai kilo", None)}, out_rules)
    assert blocks[0].lines[0] == "Test weight: -"


@pytest.mark.parametrize(
    "blocks",
    [
        [{"label": "A", "label_hi": "A", "fields": ["cord"]}],  # fields left out
        [{"label": "A", "label_hi": "A", "fields": ["cord", "cord"]}],
    ],
)
def test_every_field_must_be_in_exactly_one_block(out_rules, blocks) -> None:
    out_rules["copy_blocks"] = blocks
    with pytest.raises(ValueError, match="copy_blocks"):
        build_blocks(ROWS, out_rules)


def test_real_rules_have_hindi_labels_and_cover_every_field() -> None:
    # Presence only. A Hindi speaker still has to check the words.
    rules = load_rules()
    assert all(spec.label_hi for spec in field_specs(rules))
    assert all(block["label_hi"] for block in rules["copy_blocks"])
    for lang in ("en", "hi"):
        blocks = build_blocks({}, rules, lang)
        assert sum(len(b.lines) for b in blocks) == len(field_specs(rules))


# --- the endpoint ---


@pytest.fixture
def no_ai(monkeypatch):
    def explode(*_a, **_k):
        raise AssertionError("the output must not use an AI client")

    monkeypatch.setattr(LLMClient, "__init__", explode)
    monkeypatch.setattr(LLMClient, "complete", explode)
    monkeypatch.setattr("app.services.llm_client.get_llm_client", explode)


@pytest.fixture
def saved(client, body):
    # Weight accepted while flagged; temperature dictated; danger signs "nahi liya";
    # one unflagged empty field accepted (must not become a follow-up).
    request = change(untouched(body, "baby_weight"), "baby_weight", source="accepted_flagged")
    request = change(request, "referral_noted", source="accepted_flagged")
    assert post(client, request).status_code == 200
    return client


def test_output_endpoint(saved, no_ai) -> None:
    response = saved.get("/api/visits/1/output")
    assert response.status_code == 200
    out = response.json()
    assert (out["baby_name"], out["visit_day"], out["visit_id"]) == ("Mock Baby", 3, 1)
    rules = load_rules()
    assert [b["title"] for b in out["blocks"]] == [b["label"] for b in rules["copy_blocks"]]
    lines = [line for block in out["blocks"] for line in block["lines"]]
    labels = {s.id: s.label for s in field_specs(rules)}
    ordered = [labels[key] for block in rules["copy_blocks"] for key in block["fields"]]
    assert len(lines) == len(ordered)
    # Some labels hold a colon themselves, so match on the whole label.
    assert all(line.startswith(f"{label}: ") for line, label in zip(lines, ordered))
    values = {label: line.removeprefix(f"{label}: ") for line, label in zip(lines, ordered)}
    assert values["Baby weight"] == "3.2 kg"
    assert values["Baby temperature"] == "98.6 °F"
    assert values["Baby danger signs"] == rules["output_words"]["en"]["not_taken"]
    assert values["Mother's bleeding"] == "Nahi hai (Maa ko zyada bleeding nahi hai)"
    assert values["Referral the ASHA mentions"] == "-"  # nothing said, nothing written


def test_follow_ups_list_next_visit_skipped_and_accepted(saved, no_ai) -> None:
    items = saved.get("/api/visits/1/output").json()["follow_ups"]
    assert [(i["kind"], i["field_id"]) for i in items] == [
        ("next_visit", None),
        ("not_taken", "baby_danger_signs"),
        ("accepted_flag", "baby_weight"),
    ]
    assert (items[0]["visit_day"], items[0]["due_date"]) == (7, "2026-03-24")
    assert (items[2]["label"], items[2]["value"]) == ("Baby weight", "3.2 kg")


def test_an_acknowledged_number_warning_is_a_follow_up(client, body) -> None:
    request = change(body, "baby_temperature", value="37 celsius", number="37", acknowledged=True)
    assert post(client, request).status_code == 200
    items = client.get("/api/visits/1/output").json()["follow_ups"]
    assert ("accepted_flag", "baby_temperature") in [(i["kind"], i["field_id"]) for i in items]


def test_output_in_hindi_and_errors(saved) -> None:
    out = saved.get("/api/visits/1/output", params={"lang": "hi"}).json()
    assert out["blocks"][0]["title"] == load_rules()["copy_blocks"][0]["label_hi"]
    assert saved.get("/api/visits/1/output", params={"lang": "fr"}).status_code == 422
    assert saved.get("/api/visits/9/output").status_code == 404


# --- P4b part 0: a flagged yes/no needs a tap ---

HEAVY = RECAP.replace("Maa ko zyada bleeding nahi hai.", "Maa ko bleeding zyada hai.")


@pytest.fixture
def wrong_ai(fake_client, home, body):
    """The recap says heavy bleeding; the fake AI marks it absent."""
    quotes = QUOTES | {"mother_bleeding": ("bleeding zyada hai", "absent")}
    result = extract(HEAVY, 3, fake_client(quotes), load_rules())
    bleeding = next(f for f in result.fields if f.id == "mother_bleeding")
    assert "polarity_absent_without_negation" in bleeding.warnings
    new = copy.deepcopy(body) | {"recap_text": HEAVY}
    new["fields"] = [
        field_body(bleeding, "text") if f["id"] == "mother_bleeding" else f for f in new["fields"]
    ]
    return new


def test_accepting_a_wrong_yes_no_is_rejected(client, session, wrong_ai) -> None:
    bad = change(wrong_ai, "mother_bleeding", source="accepted_flagged")
    assert ("mother_bleeding", "needs_yes_no_tap") in problems(post(client, bad))
    assert session.exec(select(Visit)).all() == []


def test_tapping_hai_saves_and_prints_her_words(client, wrong_ai) -> None:
    good = change(wrong_ai, "mother_bleeding", source="typed_edit", polarity="present")
    assert post(client, good).status_code == 200
    lines = client.get("/api/visits/1/output").json()["blocks"][1]["lines"]
    assert lines[0] == "Mother's bleeding: Hai (Maa ko bleeding zyada hai)"


@pytest.mark.parametrize(
    "warning",
    ["polarity_absent_without_negation", "polarity_present_with_negation", "polarity_missing",
     "negation_next_to_quote", "negation_in_other_clause", "negation_in_next_sentence"],
)
def test_every_listed_warning_needs_a_tap(warning) -> None:
    assert warning in TAP_ONLY_WARNINGS


@pytest.mark.parametrize(
    ("quote", "polarity", "recap_part"),
    [
        ("zyada bleeding", "absent", "Maa ko zyada bleeding. Nahi hai."),  # next sentence
        ("bleeding zyada hai", "present", "Maa ko bukhar nahi hai, bleeding zyada hai."),  # other clause
        ("bleeding zyada hai", None, "Maa ko bleeding zyada hai."),  # no answer
    ],
)
def test_other_tap_only_flags_reject_accept(client, fake_client, body, quote, polarity, recap_part) -> None:
    recap = RECAP.replace("Maa ko zyada bleeding nahi hai.", recap_part)
    result = extract(recap, 3, fake_client(QUOTES | {"mother_bleeding": (quote, polarity)}), load_rules())
    bleeding = next(f for f in result.fields if f.id == "mother_bleeding")
    new = copy.deepcopy(body) | {"recap_text": recap}
    new["fields"] = [field_body(bleeding, "text") if f["id"] == bleeding.id else f for f in new["fields"]]
    bad = change(new, "mother_bleeding", source="accepted_flagged")
    assert ("mother_bleeding", "needs_yes_no_tap") in problems(post(client, bad))


def test_a_correct_no_prints_the_word_and_the_clause(client, body) -> None:
    assert post(client, body).status_code == 200
    lines = client.get("/api/visits/1/output").json()["blocks"][1]["lines"]
    assert lines[0] == "Mother's bleeding: Nahi hai (Maa ko zyada bleeding nahi hai)"
