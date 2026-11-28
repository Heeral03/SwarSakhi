"""P3 part A: label format, validation, old-format converter and the stub helper. No network."""

import json

import pytest

from eval.labels import LabelError, convert_old, load_labels, parse_labels, split_labels
from eval.new_recap import add_stub, numbered_sentences
from app.services.sentences import split_sentences

# Uses the test rules from conftest: feeding and cord are required; baby_weight on days 3 and 7.
TEXT = "Naal sookhi hai. Vajan 2.8 nahi 3.2 kilo hai.\nMaa ko zyada bleeding nahi hai."


def label(**changes) -> dict:
    base = {
        "id": "r01", "setting": "hinglish", "visit_day": 3, "text": TEXT,
        "expected": {
            "cord": {"sentence": "Naal sookhi hai."},
            "baby_weight": {"sentence": "Vajan 2.8 nahi 3.2 kilo hai.", "number": "3.2"},
            "mother_bleeding": {"sentence": "Maa ko zyada bleeding nahi hai.", "polarity": "absent"},
        },
        "expected_gaps": ["feeding"],
    }
    return base | changes


def errors(rules, *entries) -> str:
    with pytest.raises(LabelError) as raised:
        parse_labels(list(entries), rules)
    return "\n".join(raised.value.problems)


def test_a_good_label_loads(rules) -> None:
    (loaded,) = parse_labels([label()], rules)
    assert (loaded.id, loaded.expected["baby_weight"].number) == ("r01", "3.2")


def test_a_number_may_be_written_as_a_json_number(rules) -> None:
    entry = label()
    entry["expected"]["baby_weight"]["number"] = 3.2
    assert parse_labels([entry], rules)[0].expected["baby_weight"].number == "3.2"


@pytest.mark.parametrize("sentence", ["Naal geeli hai.", "Naal sookh", ""])
def test_a_sentence_that_is_not_in_the_text_is_an_error(rules, sentence) -> None:
    entry = label()
    entry["expected"]["cord"] = {"sentence": sentence}
    assert "r01: cord: sentence not found in the text" in errors(rules, entry)


def test_an_unknown_field_id_is_an_error(rules) -> None:
    entry = label()
    entry["expected"]["cordd"] = {"sentence": "Naal sookhi hai."}
    assert "r01: cordd: not a field in the rules" in errors(rules, entry)


@pytest.mark.parametrize(
    ("field", "change", "message"),
    [
        ("cord", {"number": "3"}, "cord: only number fields take a number"),
        ("cord", {"polarity": "absent"}, "cord: only yes/no fields take a polarity"),
        ("mother_bleeding", {"polarity": None}, "mother_bleeding: a yes/no field needs a polarity"),
        ("baby_weight", {"number": "9.9"}, "baby_weight: number 9.9 is not one of the numbers in the sentence"),
    ],
)
def test_answers_must_fit_the_field(rules, field, change, message) -> None:
    entry = label()
    entry["expected"][field] |= change
    assert message in errors(rules, entry)


def test_a_spoken_number_without_digits_is_allowed(rules) -> None:
    entry = label(text="Naal sookhi hai. Vajan dhai kilo hai.")
    entry["expected"] = {
        "cord": {"sentence": "Naal sookhi hai."},
        "baby_weight": {"sentence": "Vajan dhai kilo hai."},
    }
    assert parse_labels([entry], rules)


@pytest.mark.parametrize(
    ("gaps", "message"),
    [
        (["feeding", "cord"], "cord: is in both expected and expected_gaps"),
        (["feeding", "eyes"], "eyes: not a form field in the rules"),
        (["feeding", "mother_bleeding"], "mother_bleeding: is not required on visit day 3"),
        ([], "feeding: required on visit day 3 but in neither expected nor expected_gaps"),
    ],
)
def test_expected_gaps_must_be_consistent(rules, gaps, message) -> None:
    assert message in errors(rules, label(expected_gaps=gaps))


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"setting": "english"}, "setting"),
        ({"visit_day": 5}, "visit_day 5 is not a visit day"),
        ({"text": "   "}, "text"),
        ({"expcted": {}}, "expcted"),
    ],
)
def test_bad_entries_are_reported_clearly(rules, change, message) -> None:
    assert message in errors(rules, label(**change))


def test_repeated_ids_and_every_problem_are_reported_together(rules) -> None:
    broken = label(id="r02")
    broken["expected"]["cord"] = {"sentence": "no such words"}
    found = errors(rules, label(), label(), broken)
    assert "r01: id is used more than once" in found and "r02: cord" in found


def test_load_labels_reads_a_file_and_rejects_bad_json(rules, tmp_path) -> None:
    path = tmp_path / "labels.json"
    path.write_text(json.dumps([label()]), encoding="utf-8")
    assert len(load_labels(path, rules)) == 1
    path.write_text("[{", encoding="utf-8")
    with pytest.raises(LabelError):
        load_labels(path, rules)
    with pytest.raises(LabelError, match="not found"):
        load_labels(tmp_path / "nothing.json", rules)


# --- old format ---


def test_old_format_is_converted_with_notes_and_still_needs_filling(rules) -> None:
    old = {
        "id": "o1", "visit_day": 3, "text": TEXT, "expected_gaps": ["feeding"],
        "fields_mentioned": ["cord", "mother_bleeding", "baby_weight"], "numbers": {"baby_weight": 3.2},
    }
    new, notes = convert_old(old, rules)
    assert new["expected"] == {
        "cord": {"sentence": ""},
        "mother_bleeding": {"sentence": "", "polarity": None},
        "baby_weight": {"sentence": "", "number": "3.2"},
    }
    assert new["expected_gaps"] == ["feeding"] and new["setting"] == "hinglish"
    joined = "\n".join(notes)
    assert "cord: add the sentence" in joined
    assert "mother_bleeding: add the polarity" in joined
    assert "setting was guessed" in joined
    with pytest.raises(LabelError):
        parse_labels([new], rules)  # not usable until filled


def test_converter_reports_what_it_cannot_place(rules) -> None:
    old = {"id": "o2", "visit_day": 3, "text": "x", "fields_mentioned": [], "numbers": {"cord": 1}, "note": "y"}
    _, notes = convert_old(old, rules)
    joined = "\n".join(notes)
    assert "numbers.cord was not converted" in joined and "'note' was not converted" in joined


# --- new_recap ---


def test_sentences_are_numbered_exactly_as_the_app_splits_them() -> None:
    text = "Naal sookhi hai. Vajan 2.8 nahi 3.2 kilo hai\nTemp 98.6. नाल सूखी है। ठीक?"
    expected = [text[a:b].strip() for a, b in split_sentences(text)]
    assert numbered_sentences(text) == list(enumerate(expected, start=1))
    assert [s for _, s in numbered_sentences(text)][:2] == ["Naal sookhi hai.", "Vajan 2.8 nahi 3.2 kilo hai"]


def test_add_stub_appends_and_never_overwrites(tmp_path) -> None:
    path = tmp_path / "eval_recaps.json"
    first = add_stub(path, "  Naal sookhi hai.\n", visit_day=3)
    second = add_stub(path, "बच्चा ठीक है। नाल सूखी है।", visit_day=7)
    stored = json.loads(path.read_text(encoding="utf-8"))
    assert [e["id"] for e in stored] == [first["id"], second["id"]] == ["r01", "r02"]
    assert stored[0] == {
        "id": "r01", "setting": "hinglish", "visit_day": 3, "text": "Naal sookhi hai.",
        "expected": {}, "expected_gaps": [],
    }
    assert stored[1]["setting"] == "hindi"
    with pytest.raises(LabelError, match="already"):
        add_stub(path, "x y z", visit_day=3, recap_id="r01")
    assert len(json.loads(path.read_text(encoding="utf-8"))) == 2


def test_add_stub_refuses_to_touch_a_broken_file(tmp_path) -> None:
    path = tmp_path / "eval_recaps.json"
    path.write_text("[{ half", encoding="utf-8")
    with pytest.raises(LabelError):
        add_stub(path, "x y z", visit_day=3)
    assert path.read_text(encoding="utf-8") == "[{ half"


# --- unlabeled entries ---


def unlabeled(**changes) -> dict:
    return label(id="u1", expected={}, expected_gaps=[], labeled=False) | changes


def test_an_unlabeled_entry_is_skipped_not_an_error(rules) -> None:
    labels, skipped, notes = split_labels([label(), unlabeled()], rules)
    assert [x.id for x in labels] == ["r01"]
    assert skipped == ["u1"] and notes == []
    assert [x.id for x in parse_labels([label(), unlabeled()], rules)] == ["r01"]


def test_labeled_true_or_absent_is_checked_as_before(rules) -> None:
    assert parse_labels([label(labeled=True)], rules)
    assert "required on visit day 3" in errors(rules, label(expected={}, expected_gaps=[]))


def test_answers_on_an_unlabeled_entry_are_pointed_out(rules) -> None:
    _, skipped, notes = split_labels([label(labeled=False)], rules)
    assert skipped == ["r01"]
    assert notes == ['r01: has answers but is still "labeled": false, so it is skipped']


@pytest.mark.parametrize(
    ("change", "message"),
    [({"visit_day": 5}, "visit_day 5"), ({"text": " "}, "text is blank"), ({"setting": "x"}, "setting")],
)
def test_an_unlabeled_entry_still_needs_a_valid_header(rules, change, message) -> None:
    assert message in errors(rules, unlabeled(**change))


def test_ids_must_be_unique_across_labeled_and_unlabeled(rules) -> None:
    assert "u1: id is used more than once" in errors(rules, unlabeled(), unlabeled())


# --- spans ---


def test_a_span_may_be_a_string_or_a_list(rules) -> None:
    entry = label()
    entry["expected"]["cord"]["span"] = "naal, SOOKHI"  # same word matching as the verifier
    entry["expected"]["mother_bleeding"]["span"] = ["zyada bleeding", "Vajan 2.8"]  # any sentence
    loaded = parse_labels([entry], rules)[0]
    assert loaded.expected["cord"].spans == ["naal, SOOKHI"]
    assert loaded.expected["mother_bleeding"].spans == ["zyada bleeding", "Vajan 2.8"]
    assert loaded.expected["baby_weight"].spans == []


@pytest.mark.parametrize("span", ["naal geeli", "Naal sookh", "", ["Naal sookhi", "never said"], []])
def test_a_span_that_is_not_in_the_text_is_an_error(rules, span) -> None:
    entry = label()
    entry["expected"]["cord"]["span"] = span
    assert "r01: cord: span" in errors(rules, entry)
