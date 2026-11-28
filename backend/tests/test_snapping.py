"""Sentence snapping, through extract() with the fake client."""

import pytest

from app.schemas import ExtractedField
from app.services.extraction import extract
from app.services.verifier import verify_field

BLEEDING = "Maa ko zyada bleeding nahi hai."
ADVICE = "Maine maa ko bachche ko garam rakhne ko bola."
NEGATION = "negation_next_to_quote"


@pytest.fixture
def one(rules, fake_client):
    """one(field_id, quote, recap, polarity) -> (field, gaps)"""

    def _one(key, quote, recap, polarity=None):
        result = extract(recap, 14, fake_client({key: (quote, polarity)}), rules)
        field = next(f for f in result.fields if f.id == key)
        return field, [(g.field_key, g.kind) for g in result.gaps if g.field_key == key]

    return _one


def test_dropped_word_comes_back_with_the_sentence(one) -> None:
    field, gaps = one("mother_bleeding", "bleeding nahi", f"{BLEEDING} {ADVICE}", "absent")
    assert field.value == BLEEDING
    assert "zyada" in field.value
    assert field.quote == "bleeding nahi"  # kept for the audit log
    assert (field.warnings, gaps) == ([], [])


def test_negation_in_the_previous_sentence_is_not_flagged(one, rules, fake_client) -> None:
    rules["fields"].append({"id": "advice_given", "label": "Test advice", "kind": "text"})
    field, gaps = one("advice_given", "garam rakhne ko bola", f"{BLEEDING} {ADVICE}")
    assert (field.value, field.warnings, gaps) == (ADVICE, [], [])


@pytest.mark.parametrize(
    "raw",
    [f"{BLEEDING} {ADVICE}", f"nahi. {ADVICE}", f"{ADVICE} Nahi.", f"nahi\n{ADVICE}\nnahi", f"नहीं। {ADVICE} ना?"],
)
def test_negation_window_does_not_cross_a_boundary(rules, raw) -> None:
    result = verify_field(ExtractedField(value="x", quote="Maine maa ko"), raw, rules)
    assert (result.status, result.warnings) == ("verified_exact", [])


@pytest.mark.parametrize("raw", ["bukhar nahi hai. theek. ok.", "theek. nahi hai bukhar. ok."])
def test_negation_window_still_works_inside_a_sentence(rules, raw) -> None:
    result = verify_field(ExtractedField(value="x", quote="bukhar"), raw, rules)
    assert result.warnings == [NEGATION]


def test_number_field_still_flags_a_negation_in_its_sentence(one) -> None:
    field, gaps = one("baby_temperature", "temperature 98.6", "temperature 98.6 nahi hai. theek.")
    assert field.warnings == [NEGATION]
    assert gaps == [("baby_temperature", "needs_check")]


@pytest.mark.parametrize(
    ("quote", "sentence"),
    [("vajan 2.8", "Vajan 2.8 kilo hai."), ("temp 98.6", "Aaj temp 98.6 tha.")],
)
def test_decimals_do_not_split_the_snapped_sentence(one, quote, sentence) -> None:
    field, _ = one("cord", quote, f"Pehla vakya. {sentence} Aakhri vakya.")
    assert field.value == sentence


def test_devanagari_sentence_snaps(one) -> None:
    sentence = "माँ को ज़्यादा खून नहीं बह रहा है।"
    field, _ = one("mother_bleeding", "खून नहीं बह रहा", f"नाल सूखी है। {sentence} बच्चा ठीक है।", "absent")
    assert (field.value, field.warnings) == (sentence, [])


def test_quote_crossing_a_boundary_uses_both_sentences(one) -> None:
    recap = "Pehla. Naal sookhi hai. Aankhen saaf hain. Aakhri."
    field, _ = one("cord", "sookhi hai. Aankhen", recap)
    assert field.value == "Naal sookhi hai. Aankhen saaf hain."


def test_quote_in_two_different_sentences_shows_both_and_flags(one) -> None:
    recap = "Kal bleeding thi. Beech ki baat. Aaj bleeding nahi hai."
    field, gaps = one("cord", "bleeding", recap)
    assert field.value == "Kal bleeding thi. Aaj bleeding nahi hai."
    assert field.warnings == ["quote_in_multiple_sentences"]
    assert gaps == [("cord", "needs_check")]


def test_the_same_sentence_repeated_is_not_flagged(one) -> None:
    field, _ = one("cord", "naal sookhi", "Naal sookhi hai. naal sookhi hai!")
    assert (field.value, field.warnings) == ("Naal sookhi hai.", [])


def test_polarity_is_checked_in_every_matching_sentence(one) -> None:
    recap = "Bleeding nahi hai. Raat ko bleeding hui."
    field, _ = one("mother_bleeding", "bleeding", recap, "absent")
    assert field.warnings == ["quote_in_multiple_sentences", "polarity_absent_without_negation"]


LONG_UNPUNCTUATED = "aaj ghar gayi thi " * 8 + "maa ko zyada bleeding nahi hai aur naal sookhi hai"


def test_long_recap_without_punctuation_is_not_snapped(one) -> None:
    assert len(LONG_UNPUNCTUATED) > 150
    field, gaps = one("cord", "naal sookhi", LONG_UNPUNCTUATED)
    assert (field.value, field.display_text) == ("naal sookhi", "naal sookhi")
    assert field.warnings == [NEGATION, "not_snapped"]  # old behaviour, plus the new warning
    assert gaps == [("cord", "needs_check")]


@pytest.mark.parametrize(
    ("length", "ending", "snapped"),
    [(150, "", True), (151, "", False), (151, ".", False), (200, ". ok.", True)],
)
def test_snap_thresholds(one, length, ending, snapped) -> None:
    recap = ("naal sookhi " + "a" * length)[: length - len(ending)] + ending
    field, _ = one("cord", "naal sookhi", recap)
    assert ("not_snapped" not in field.warnings) is snapped


def test_short_recap_without_punctuation_snaps_to_all_of_it(one) -> None:
    field, _ = one("cord", "naal sookhi", "aaj naal sookhi hai")
    assert (field.value, field.warnings) == ("aaj naal sookhi hai", [])


def test_number_field_keeps_the_number_and_shows_the_sentence(one) -> None:
    sentence = "Bachche ka vajan 2.8 nahi 3.2 kilo hai."
    field, gaps = one("baby_weight", "vajan 2.8 nahi 3.2", f"Pehla. {sentence} Aakhri.")
    assert (field.value, field.display_text, field.quote) == ("3.2", sentence, "vajan 2.8 nahi 3.2")
    assert field.warnings == ["multiple_numbers"]
    assert gaps == [("baby_weight", "needs_check")]


def test_number_without_digits_shows_the_sentence(one) -> None:
    field, _ = one("baby_weight", "vajan dhai kilo", "Vajan dhai kilo hai. Ok.")
    assert (field.value, field.display_text) == (None, "Vajan dhai kilo hai.")


@pytest.mark.parametrize(
    ("polarity", "sentence", "expected"),
    [
        ("absent", BLEEDING, []),
        ("present", BLEEDING, ["polarity_present_with_negation"]),
        ("present", "Maa ko zyada bleeding hai.", []),
        ("absent", "Maa ko zyada bleeding hai.", ["polarity_absent_without_negation"]),
        (None, BLEEDING, ["polarity_missing"]),
    ],
)
def test_polarity_is_checked_on_the_snapped_sentence(one, polarity, sentence, expected) -> None:
    # The quote itself holds no negation word.
    field, _ = one("mother_bleeding", "zyada bleeding", f"{sentence} Ok.", polarity)
    assert (field.value, field.warnings) == (sentence, expected)


def test_a_quote_that_is_not_found_stays_cleared(one) -> None:
    # The sentence is real, but this quote is not in it.
    field, _ = one("mother_bleeding", "bleeding hai", BLEEDING, "present")
    assert (field.status, field.reason) == ("cleared", "quote_not_found")
    assert (field.value, field.display_text, field.polarity, field.warnings) == (None, None, None, [])
