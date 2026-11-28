"""P2c: two flag-only checks for yes/no fields."""

import pytest

from app.schemas import ExtractedField
from app.services.extraction import extract
from app.services.verifier import verify_field

OTHER_CLAUSE = "negation_in_other_clause"
NEXT_SENTENCE = "negation_in_next_sentence"
NEW = {OTHER_CLAUSE, NEXT_SENTENCE}
FEVER_AND_BLEEDING = "Maa ko bukhar nahi hai, bleeding zyada hai."


@pytest.fixture
def check(rules):
    """New-warning view of one field, straight from the verifier."""

    def _check(quote, raw, key="mother_bleeding", polarity="present"):
        field = ExtractedField(value=quote, quote=quote, polarity=polarity)
        result = verify_field(field, raw, rules, field_key=key)
        assert (result.status, result.quote) == ("verified_exact", quote)  # flag only
        return [w for w in result.warnings if w in NEW]

    return _check


@pytest.fixture
def one(rules, fake_client):
    """The whole pipeline, snapping and gaps included."""

    def _one(quote, recap, key="mother_bleeding", polarity="present"):
        result = extract(recap, 14, fake_client({key: (quote, polarity)}), rules)
        field = next(f for f in result.fields if f.id == key)
        return field, [(g.field_key, g.kind) for g in result.gaps if g.field_key == key]

    return _one


# --- the required cases, end to end ---


@pytest.mark.parametrize("polarity", ["absent", "present", None])
def test_negation_in_another_clause_warns_for_any_polarity(one, polarity) -> None:
    field, gaps = one("bleeding zyada hai", FEVER_AND_BLEEDING, polarity=polarity)
    assert OTHER_CLAUSE in field.warnings
    assert NEXT_SENTENCE not in field.warnings
    assert (field.status, field.value, field.quote) == ("verified_exact", "bleeding zyada hai", "bleeding zyada hai")
    assert gaps == [("mother_bleeding", "needs_check")]


def test_no_word_starting_the_next_sentence_warns(one) -> None:
    field, gaps = one("Bachcha doodh pee raha", "Bachcha doodh pee raha. Nahi hai.", key="baby_danger_signs")
    assert field.warnings == [NEXT_SENTENCE]
    assert (field.status, field.value) == ("verified_exact", "Bachcha doodh pee raha.")
    assert gaps == [("baby_danger_signs", "needs_check")]


def test_negation_in_the_same_clause_gets_no_new_warning(one) -> None:
    field, gaps = one("Maa ko zyada bleeding nahi hai", "Maa ko zyada bleeding nahi hai.", polarity="absent")
    assert (field.warnings, gaps) == ([], [])


def test_non_polarity_field_gets_no_new_warning(one, rules) -> None:
    rules["fields"].append({"id": "advice_given", "label": "Test advice", "kind": "text"})
    field, gaps = one("Maine maa ko bola", "Maa ko zyada bleeding nahi hai. Maine maa ko bola.", key="advice_given")
    assert (field.warnings, gaps) == ([], [])


@pytest.mark.parametrize("key", ["cord", "feeding"])
def test_both_checks_apply_to_polarity_fields_only(check, key) -> None:
    assert check("bleeding zyada", "bukhar nahi, bleeding zyada. Nahi.", key=key) == []


def test_previous_sentence_is_still_ignored_for_a_polarity_field(check) -> None:
    assert check("Maine maa ko bola", "Maa ko zyada bleeding nahi. Maine maa ko bola.") == []


@pytest.mark.parametrize(
    "raw", ["bleeding zyada hai.", "Aaj bleeding zyada hai kal se. Ok.", "bukhar nahi hai. bleeding zyada hai."]
)
def test_one_clause_gets_no_new_warning(check, raw) -> None:
    assert check("bleeding zyada hai", raw) == []


def test_sentence_without_clause_breaks_and_with_negation_gets_no_new_warning(check) -> None:
    assert check("bleeding", "bukhar nahi hai bleeding zyada hai") == []


def test_devanagari(one) -> None:
    sentence = "माँ को बुखार नहीं है, ब्लीडिंग ज़्यादा है।"
    field, gaps = one("ब्लीडिंग ज़्यादा है", sentence, polarity="present")
    assert OTHER_CLAUSE in field.warnings
    assert field.value == "ब्लीडिंग ज़्यादा है"
    assert gaps == [("mother_bleeding", "needs_check")]


def test_devanagari_next_sentence(check) -> None:
    assert check("बच्चा दूध पी रहा", "बच्चा दूध पी रहा। नहीं है।") == [NEXT_SENTENCE]


# --- clause splitting ---


@pytest.mark.parametrize("word", ["aur", "lekin", "par", "but", "and", "AUR"])
def test_each_clause_word_splits(check, word) -> None:
    assert check("bleeding zyada hai", f"bukhar nahi hai {word} bleeding zyada hai") == [OTHER_CLAUSE]


def test_negation_after_the_quote_clause_also_warns(check) -> None:
    assert check("bleeding zyada hai", "bleeding zyada hai, bukhar nahi hai") == [OTHER_CLAUSE]


def test_clause_word_inside_another_word_does_not_split(check) -> None:
    assert check("bleeding", "nahi paraya bleeding") == []


def test_clause_breaks_come_from_rules(check, rules) -> None:
    raw = "bukhar nahi hai magar bleeding zyada hai"
    assert check("bleeding zyada hai", raw) == []
    rules["clause_breaks"] = ["magar"]
    assert check("bleeding zyada hai", raw) == [OTHER_CLAUSE]


def test_quote_covering_both_clauses_owns_their_negations(check) -> None:
    assert check("nahi hai, bleeding zyada", FEVER_AND_BLEEDING) == []
    assert check("nahi hai aur bleeding", "bukhar nahi hai aur bleeding zyada") == []


def test_a_third_clause_still_warns_when_the_quote_covers_two(check) -> None:
    assert check("bukhar hai, bleeding zyada", "bukhar hai, bleeding zyada, dard nahi") == [OTHER_CLAUSE]


def test_repeated_quote_warns_once_if_any_place_matches(check) -> None:
    raw = "bleeding zyada. Phir bukhar nahi, bleeding zyada. Nahi."
    assert check("bleeding zyada", raw) == [OTHER_CLAUSE, NEXT_SENTENCE]


# --- next sentence ---


@pytest.mark.parametrize("raw", ["doodh pee raha. Phir nahi.", "doodh pee raha. Ok. Nahi.", "doodh pee raha."])
def test_only_the_first_word_of_the_very_next_sentence_counts(check, raw) -> None:
    assert check("doodh pee raha", raw) == []


def test_next_sentence_is_counted_from_the_end_of_a_crossing_quote(check) -> None:
    assert check("raha. Abhi", "doodh pee raha. Abhi. Nahi.") == [NEXT_SENTENCE]


# --- configuration ---


def test_missing_clause_breaks_raises(check, rules) -> None:
    del rules["clause_breaks"]
    with pytest.raises(KeyError, match="clause_breaks"):
        check("naal sookhi", "naal sookhi")


@pytest.mark.parametrize("bad", [None, "aur", [], ["aur", True], ["aur", ""], ["aur phir"], [","]])
def test_bad_clause_breaks_raises(check, rules, bad) -> None:
    rules["clause_breaks"] = bad
    with pytest.raises(ValueError, match="clause_breaks"):
        check("naal sookhi", "naal sookhi")
