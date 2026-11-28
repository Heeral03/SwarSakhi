"""P2d: a text value is the clause that holds the quote, not the whole sentence."""

import pytest

from app.services.extraction import extract

NEGATION = "negation_next_to_quote"
MIXED = "Maa ko zyada bleeding nahi hai aur haan, maa ka temperature 98.6 hai."
DEVANAGARI = "मां को ज्यादा bleeding नहीं है और हां, मां का temperature 98.6 है।"


@pytest.fixture
def one(rules, fake_client):
    rules["fields"].append({"id": "mother_temperature", "label": "Test mother temp", "kind": "number"})

    def _one(key, quote, recap, polarity=None):
        result = extract(recap, 14, fake_client({key: (quote, polarity)}), rules)
        field = next(f for f in result.fields if f.id == key)
        assert field.status == "verified_exact"
        assert field.quote == quote  # the AI quote is kept as it was
        return field

    return _one


def test_two_facts_in_one_sentence_are_separated(one) -> None:
    field = one("mother_bleeding", "Maa ko zyada bleeding nahi hai", MIXED, "absent")
    assert (field.value, field.display_text) == ("Maa ko zyada bleeding nahi hai",) * 2
    assert "98.6" not in field.value
    assert field.warnings == []


def test_second_fact_of_the_same_sentence(one) -> None:
    field = one("mother_temperature", "maa ka temperature 98.6 hai", MIXED)
    assert (field.value, field.display_text) == ("98.6", "maa ka temperature 98.6 hai")
    assert field.warnings == []


def test_devanagari_gives_the_same_split(one) -> None:
    bleeding = one("mother_bleeding", "मां को ज्यादा bleeding नहीं है", DEVANAGARI, "absent")
    assert (bleeding.value, bleeding.warnings) == ("मां को ज्यादा bleeding नहीं है", [])
    temperature = one("mother_temperature", "temperature 98.6", DEVANAGARI)
    assert (temperature.value, temperature.display_text) == ("98.6", "मां का temperature 98.6 है")


@pytest.mark.parametrize("recap", [MIXED, "Maa ko zyada bleeding nahi hai. Theek."])
def test_zyada_stays_when_the_ai_quote_is_short(one, recap) -> None:
    field = one("mother_bleeding", "bleeding nahi", recap, "absent")
    assert field.value.startswith("Maa ko zyada bleeding nahi hai")
    assert "98.6" not in field.value


@pytest.mark.parametrize(
    ("quote", "recap", "value"),
    [
        ("vajan 2", "Bachche ka vajan 2,5 kilo hai, naal sookhi hai.", "Bachche ka vajan 2,5 kilo hai"),
        ("temp 98.6", "Aaj temp 98.6 tha, naal sookhi hai.", "Aaj temp 98.6 tha"),
        ("वज़न २", "बच्चे का वज़न २,५ किलो है, नाल सूखी है।", "बच्चे का वज़न २,५ किलो है"),
    ],
)
def test_number_punctuation_does_not_split(one, quote, recap, value) -> None:
    assert one("cord", quote, recap + " Ok.").value == value


def test_comma_with_a_space_between_numbers_still_splits(one) -> None:
    assert one("cord", "din 2", "aaj din 2, 5 baje aayi. Ok.").value == "aaj din 2"


@pytest.mark.parametrize(
    ("quote", "recap", "value"),
    [
        ("khatra dikha", "Sab dekha, nahi koi khatra dikha. Ok.", "nahi koi khatra dikha"),
        ("zyada bleeding", "Dekha aur no zyada bleeding. Ok.", "no zyada bleeding"),
        ("नहीं कोई खतरा", "देखा, नहीं कोई खतरा। ठीक।", "नहीं कोई खतरा"),
    ],
)
def test_clause_starting_with_a_no_word_keeps_it(one, quote, recap, value) -> None:
    assert one("cord", quote, recap).value == value


@pytest.mark.parametrize(
    ("recap", "value"),
    [
        ("Sab dekha aur haan naal sookhi hai. Ok.", "naal sookhi hai"),
        ("Sab dekha, haan haan naal sookhi hai. Ok.", "naal sookhi hai"),
        ("सब देखा और हाँ नाल सूखी है। ठीक।", "नाल सूखी है"),
    ],
)
def test_leading_break_word_and_haan_are_dropped(one, recap, value) -> None:
    quote = "नाल सूखी" if "नाल" in recap else "naal sookhi"
    assert one("cord", quote, recap).value == value


def test_haan_and_break_words_elsewhere_are_kept(one) -> None:
    assert one("cord", "naal sookhi", "Sab dekha, naal sookhi hai haan. Ok.").value == "naal sookhi hai haan"


@pytest.mark.parametrize("quote", ["aur haan naal sookhi", "haan naal sookhi"])
def test_never_cuts_inside_the_quote(one, quote) -> None:
    field = one("cord", quote, "Sab dekha aur haan naal sookhi hai. Ok.")
    assert quote in field.value
    assert field.value == f"{quote} hai"


def test_quote_ending_on_a_break_word_keeps_it(one) -> None:
    assert one("cord", "sookhi hai aur", "Dekha, naal sookhi hai aur theek lagi. Ok.").value == "naal sookhi hai aur"


def test_quote_over_two_clauses_uses_both(one) -> None:
    recap = "Pehle baat, naal sookhi hai, aankhen saaf hain, bas itna. Ok."
    assert one("cord", "hai, aankhen", recap).value == "naal sookhi hai, aankhen saaf hain"


def test_quote_over_two_sentences_keeps_whole_sentences(one) -> None:
    recap = "Pehla, naal sookhi hai. Aankhen saaf, theek. Ok."
    assert one("cord", "sookhi hai. Aankhen", recap).value == "Pehla, naal sookhi hai. Aankhen saaf, theek."


@pytest.mark.parametrize(
    "quote",
    ["Maa ko zyada bleeding nahi hai aur haan, maa ka temperature 98.6 hai", "bleeding nahi hai aur haan, maa ka"],
)
def test_quote_reaching_every_clause_gives_the_whole_sentence(one, quote) -> None:
    assert one("cord", quote, MIXED + " Ok.").value == MIXED


def test_one_clause_sentence_keeps_its_end_punctuation(one) -> None:
    assert one("cord", "naal sookhi", "Naal sookhi hai? Ok.").value == "Naal sookhi hai?"


def test_a_question_mark_after_the_last_clause_is_kept(one) -> None:
    assert one("cord", "sookhi hai", "Dekha, naal sookhi hai? Ok.").value == "naal sookhi hai?"


@pytest.mark.parametrize(
    ("quote", "recap"),
    [("bukhar", "Sab theek, bukhar, nahi hai."), ("sookhi", "Dekha aur sookhi aur theek.")],
)
def test_a_clause_under_two_words_falls_back_to_the_sentence(one, quote, recap) -> None:
    assert one("cord", quote, recap + " Ok.").value == recap


# --- the checks run on the clause ---


@pytest.mark.parametrize(
    "recap",
    ["Bachcha doodh pee raha hai, nahi pata. Ok.", "Nahi, bachcha doodh pee raha hai. Ok."],
)
def test_no_word_just_outside_the_clause_is_flagged_on_any_text_field(one, recap) -> None:
    field = one("cord", "doodh pee raha", recap)
    assert "nahi" not in field.value.lower()
    assert field.warnings == [NEGATION]


def test_no_word_in_another_sentence_is_not_flagged(one) -> None:
    field = one("cord", "doodh pee raha", "Bukhar nahi. Dekha, bachcha doodh pee raha hai. Nahi.")
    assert field.warnings == []


def test_every_occurrence_is_checked_even_when_the_text_repeats(one) -> None:
    recap = "Naal sookhi hai. Naal sookhi hai, nahi pata. Ok."
    field = one("cord", "naal sookhi", recap)
    assert (field.value, field.warnings) == ("Naal sookhi hai.", [NEGATION])


@pytest.mark.parametrize(
    ("polarity", "expected"),
    [
        ("absent", ["polarity_absent_without_negation", "negation_in_other_clause", NEGATION]),
        ("present", ["negation_in_other_clause", NEGATION]),
    ],
)
def test_polarity_is_checked_on_the_clause(one, polarity, expected) -> None:
    field = one("mother_bleeding", "bleeding zyada hai", "Maa ko bukhar nahi hai, bleeding zyada hai.", polarity)
    assert field.value == "bleeding zyada hai"
    assert sorted(field.warnings) == sorted(expected)


def test_number_fields_keep_their_value_and_warnings(one) -> None:
    recap = "Sab dekha, vajan 2.8 nahi 3.2 kilo hai, theek. Ok."
    field = one("baby_weight", "vajan 2.8 nahi 3.2", recap)
    assert (field.value, field.display_text) == ("3.2", "vajan 2.8 nahi 3.2 kilo hai")
    assert field.warnings == ["multiple_numbers"]


def test_text_that_cannot_be_aligned_falls_back_to_the_sentence(one) -> None:
    # "№" is a symbol that turns into the letters "no" when normalized.
    recap = "Dekha, ghar № 5 me naal sookhi hai. Ok."
    assert one("cord", "naal sookhi", recap).value == "Dekha, ghar № 5 me naal sookhi hai."


@pytest.mark.parametrize("bad", [None, "haan", [True], ["do shabd"]])
def test_bad_clause_fillers_raises(one, rules, bad) -> None:
    rules["clause_fillers"] = bad
    with pytest.raises(ValueError, match="clause_fillers"):
        one("cord", "naal sookhi", "naal sookhi hai")


def test_missing_clause_fillers_raises(one, rules) -> None:
    del rules["clause_fillers"]
    with pytest.raises(KeyError, match="clause_fillers"):
        one("cord", "naal sookhi", "naal sookhi hai")
