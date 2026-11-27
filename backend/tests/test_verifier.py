import pytest

from app.schemas import FIELD_KEYS, ExtractedField, VerifiedExtraction
from app.services.gaps import find_gaps
from app.services.verifier import normalize, verify_extraction, verify_field


@pytest.fixture
def check(rules):
    def _check(value, quote, raw, *, field_key=None, polarity=None):
        field = ExtractedField(value=value, quote=quote, polarity=polarity)
        return verify_field(field, raw, rules, field_key=field_key)

    return _check


def assert_cleared(result, reason: str) -> None:
    assert (result.status, result.reason) == ("cleared", reason)
    assert result.value is None
    assert result.quote is None


def test_normalize_case_punctuation_and_spaces() -> None:
    assert normalize("  Naal,   SOOKHI hai!! (aaj) ") == "naal sookhi hai aaj"


def test_normalize_applies_nfkc() -> None:
    assert normalize("ﬁne １２") == "fine 12"


def test_normalize_keeps_devanagari_vowel_signs() -> None:
    assert normalize("बच्चे को बुखार नहीं है।") == "बच्चे को बुखार नहीं है"


def test_exact_match(check) -> None:
    result = check("sookhi", "naal sookhi hai", "aaj naal sookhi hai aur sab theek")
    assert result.status == "verified_exact"
    assert (result.value, result.quote) == ("sookhi", "naal sookhi hai")
    assert result.reason is None
    assert result.warnings == []


def test_match_differing_only_in_case_and_punctuation(check) -> None:
    result = check("dry", "Naal sookhi hai.", "naal, SOOKHI hai")
    assert result.status == "verified_exact"
    assert result.quote == "Naal sookhi hai."  # the original quote is kept


def test_hinglish_in_roman_script(check) -> None:
    raw = "Bachcha aaj theek hai, doodh achhe se pee raha hai, mummy ko zyada bleeding nahi hai."
    result = check("doodh pee raha hai", "doodh achhe se pee raha hai", raw)
    assert result.status == "verified_exact"


def test_devanagari_with_vowel_signs(check) -> None:
    raw = "आज घर गई थी। बच्चे को बुखार नहीं है, दूध पी रहा है।"
    result = check("बुखार नहीं", "बच्चे को बुखार नहीं है", raw)
    assert result.status == "verified_exact"


def test_one_wrong_character_in_a_long_quote_is_cleared(check) -> None:
    raw = "aaj bachcha doodh achhe se pee raha hai aur so raha hai"
    assert_cleared(check("feeding well", "doodh achhe se pee rahe hai", raw), "quote_not_found")


def test_quote_longer_than_recap_is_cleared(check) -> None:
    result = check("x", "bukhar nahi hai aur bachcha doodh pee raha hai", "bukhar nahi hai")
    assert_cleared(result, "quote_not_found")


def test_invented_quote_is_cleared(check) -> None:
    result = check("dry", "cord is completely dry", "bachcha so raha hai, doodh pee raha hai")
    assert_cleared(result, "quote_not_found")


@pytest.mark.parametrize("value", [None, "", "   "])
def test_null_or_blank_value_is_empty(value, check) -> None:
    result = check(value, "naal sookhi hai", "naal sookhi hai")
    assert result.status == "empty"
    assert (result.value, result.quote, result.reason) == (None, None, None)


@pytest.mark.parametrize("quote", [None, "", "   "])
def test_value_without_quote_is_cleared(quote, check) -> None:
    assert_cleared(check("dry", quote, "naal sookhi hai"), "no_quote")


@pytest.mark.parametrize("quote", ["ok", "a.", "!!!"])
def test_short_quote_is_cleared(quote, check) -> None:
    assert_cleared(check("fine", quote, "ok a !!! sab ok"), "quote_too_short")


def test_number_not_in_quote_warns_but_keeps_value(check) -> None:
    result = check("2.5 kg", "vajan dhai kilo hai", "bachche ka vajan dhai kilo hai")
    assert result.status == "verified_exact"
    assert result.value == "2.5 kg"
    assert result.warnings == ["number_not_in_quote"]


def test_number_in_quote_has_no_warning(check) -> None:
    result = check("98.6", "temperature 98.6 hai", "baby ka temperature 98.6 hai")
    assert result.warnings == []


def test_part_of_a_longer_number_does_not_count(check) -> None:
    result = check("9", "temperature 98 hai", "temperature 98 hai")
    assert result.warnings == ["number_not_in_quote"]


def test_devanagari_digits_match_ascii_digits(check) -> None:
    result = check("3 kg", "वजन ३ किलो है", "बच्चे का वजन 3 किलो है")
    assert result.status == "verified_exact"
    assert result.warnings == []


def test_verify_extraction_runs_every_field(make_extraction, rules) -> None:
    extraction = make_extraction(
        cord=("sookhi", "naal sookhi hai"),
        eyes=("saaf", "aankhen bilkul saaf hain"),
    )
    verified = verify_extraction(extraction, "naal sookhi hai", rules)
    assert verified.cord.status == "verified_exact"
    assert_cleared(verified.eyes, "quote_not_found")
    assert all(getattr(verified, key).status == "empty" for key in FIELD_KEYS if key not in ("cord", "eyes"))


def test_verify_extraction_does_not_mutate_input(make_extraction, rules) -> None:
    extraction = make_extraction(cord=("dry", "never said this at all"))
    before = extraction.model_copy(deep=True)
    verify_extraction(extraction, "naal sookhi hai", rules)
    assert extraction == before


# --- P1b: whole-token matching ---

NEGATION = "negation_next_to_quote"


@pytest.mark.parametrize(
    ("quote", "raw"),
    [
        ("bleeding hai", "bleeding nahi hai"),
        (
            "mummy ko pet mein dard aur zyada bleeding hai",
            "mummy ko pet mein dard aur zyada bleeding nahi hai",
        ),
        ("खून बह रहा है", "खून नहीं बह रहा है"),
        ("आज बच्चे को सुबह से बुखार है", "आज बच्चे को सुबह से बुखार नहीं है"),
    ],
    ids=["short", "long", "devanagari-short", "devanagari-long"],
)
def test_dropped_negation_is_cleared(check, quote, raw) -> None:
    assert_cleared(check("bleeding present", quote, raw), "quote_not_found")


def test_changed_digit_is_cleared(check) -> None:
    result = check("99.6", "baby ka temperature aaj 99.6 hai", "baby ka temperature aaj 98.6 hai")
    assert_cleared(result, "quote_not_found")


@pytest.mark.parametrize(
    ("quote", "raw"),
    [("sookh", "naal sookhi hai"), ("naal sookh", "naal sookhi nahi hai"), ("aal sookhi", "naal sookhi hai")],
)
def test_quote_cut_inside_a_word_is_cleared(check, quote, raw) -> None:
    assert_cleared(check("dry", quote, raw), "quote_not_found")


def test_tokens_must_be_contiguous(check) -> None:
    assert_cleared(check("dry", "naal hai", "naal sookhi hai"), "quote_not_found")


# --- P1b: negation guard ---


@pytest.mark.parametrize(
    ("quote", "raw"),
    [
        ("bachche ko bukhar", "bachche ko bukhar nahi hai"),
        ("बच्चे को बुखार", "बच्चे को बुखार नहीं है"),
        ("bukhar hai", "nahi bukhar hai"),
        ("bukhar hai", "nahi aaj bukhar hai"),
        ("bachche ko bukhar", "bachche ko bukhar bilkul nahi"),
    ],
    ids=["after", "devanagari-after", "before", "two-before", "two-after"],
)
def test_negation_next_to_quote_warns_and_keeps_field(check, quote, raw) -> None:
    result = check("fever", quote, raw)
    assert (result.status, result.value, result.quote) == ("verified_exact", "fever", quote)
    assert result.warnings == [NEGATION]


@pytest.mark.parametrize("raw", ["bukhar aaj subah se nahi", "nahi aaj subah se bukhar"])
def test_negation_four_tokens_away_is_outside_the_window(check, raw) -> None:
    assert check("fever", "bukhar", raw).warnings == []


def test_negation_words_are_normalized_before_comparing(check) -> None:
    # The fixture lists "Without" with a capital letter.
    assert check("x", "doodh diya", "without doodh diya").warnings == [NEGATION]


def test_negation_word_inside_another_word_does_not_count(check) -> None:
    assert check("x", "doodh diya", "naal doodh diya notun").warnings == []


@pytest.mark.parametrize(
    ("quote", "raw"),
    [
        ("bukhar nahi hai", "bachche ko bukhar nahi hai aaj"),
        ("बुखार नहीं है", "बच्चे को बुखार नहीं है आज"),
    ],
)
def test_quote_that_includes_the_negation_has_no_warning(check, quote, raw) -> None:
    assert check("no fever", quote, raw).warnings == []


def test_quote_appearing_twice_once_next_to_negation_warns_once(check) -> None:
    raw = "doodh pee raha hai subah se theek aur raat ko doodh pee raha nahi"
    assert check("feeding", "doodh pee raha", raw).warnings == [NEGATION]


def test_overlapping_occurrences_are_all_checked(check) -> None:
    assert check("x", "ha ha", "ha ha ha ok ok ok nahi").warnings == []
    assert check("x", "ha ha", "ha ha ha nahi").warnings == [NEGATION]


@pytest.mark.parametrize(
    "quote",
    ["naal sookhi", "pee raha hai", "naal sookhi hai aur doodh pee raha hai"],
    ids=["start", "end", "whole-recap"],
)
def test_quote_at_the_edges_has_no_false_warning(check, quote) -> None:
    result = check("ok", quote, "naal sookhi hai aur doodh pee raha hai")
    assert (result.status, result.warnings) == ("verified_exact", [])


def test_quote_at_start_does_not_wrap_around_to_the_end(check) -> None:
    assert check("ok", "naal sookhi", "naal sookhi hai aur bukhar nahi").warnings == []


# --- P1b: polarity cross-check ---

ABSENT = "polarity_absent_without_negation"
PRESENT = "polarity_present_with_negation"


@pytest.mark.parametrize(
    ("polarity", "quote", "expected"),
    [
        ("absent", "zyada bleeding hai", [ABSENT]),
        ("present", "bleeding nahi hai", [PRESENT]),
        ("present", "खून नहीं बह रहा", [PRESENT]),
        ("absent", "bleeding nahi hai", []),
        ("present", "zyada bleeding hai", []),
        (None, "zyada bleeding hai", ["polarity_missing"]),
        (None, "bleeding nahi hai", ["polarity_missing"]),
    ],
)
def test_polarity_cross_check(check, polarity, quote, expected) -> None:
    result = check("x", quote, quote, field_key="mother_bleeding", polarity=polarity)
    assert (result.status, result.warnings) == ("verified_exact", expected)


@pytest.mark.parametrize(("polarity", "quote"), [("absent", "naal sookhi"), ("present", "naal sookhi nahi")])
def test_polarity_ignored_for_other_fields(check, polarity, quote) -> None:
    assert check("x", quote, quote, field_key="cord", polarity=polarity).warnings == []


def test_polarity_and_negation_warnings_can_both_apply(check) -> None:
    result = check(
        "x", "zyada bleeding", "zyada bleeding nahi hai", field_key="mother_bleeding", polarity="absent"
    )
    assert result.warnings == [NEGATION, ABSENT]


def test_polarity_rejects_other_values() -> None:
    with pytest.raises(ValueError):
        ExtractedField(value="x", quote="x y z", polarity="maybe")


def test_verify_extraction_applies_polarity_by_field(make_extraction, rules) -> None:
    extraction = make_extraction(mother_bleeding=("none", "bleeding hai"), cord=("x", "naal sookhi"))
    extraction.mother_bleeding.polarity = "absent"
    extraction.cord.polarity = "absent"
    verified = verify_extraction(extraction, "bleeding hai aur phir se sab naal sookhi", rules)
    assert verified.mother_bleeding.warnings == [ABSENT]
    assert verified.cord.warnings == []


# --- P1b: configuration must not silently switch a guard off ---


@pytest.mark.parametrize("key", ["negation_words", "polarity_fields"])
def test_missing_guard_config_raises(make_extraction, rules, key) -> None:
    del rules[key]
    with pytest.raises(KeyError):
        verify_extraction(make_extraction(cord=("x", "naal sookhi")), "naal sookhi", rules)


def test_non_string_negation_word_raises(check, rules) -> None:
    rules["negation_words"] = ["nahi", False]  # what YAML makes of an unquoted `no`
    with pytest.raises(ValueError):
        check("x", "naal sookhi", "naal sookhi")


def test_misspelled_polarity_field_raises(check, rules) -> None:
    rules["polarity_fields"] = ["mother_bleding"]
    with pytest.raises(ValueError):
        check("x", "naal sookhi", "naal sookhi")


# --- P1b: the reason stays visible ---


def test_cleared_optional_field_keeps_its_reason_and_raises_no_gap(make_extraction, rules) -> None:
    extraction = make_extraction(
        feeding=("ok", "doodh pee raha"),
        cord=("dry", "naal sookhi"),
        referral_noted=("referred", "hospital bheja tha"),
    )
    verified = verify_extraction(extraction, "doodh pee raha aur naal sookhi", rules)
    assert verified.referral_noted.reason == "quote_not_found"
    assert verified.model_dump()["referral_noted"]["reason"] == "quote_not_found"
    assert find_gaps(verified, 14, rules) == []


# --- P1c: decimal numbers stay one token ---


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("98.6", "98.6"),
        ("Temp 98.6.", "temp 98.6"),
        ("वजन ९८.६।", "वजन 98.6"),
        ("end. 5 din", "end 5 din"),
        ("din 3. 4 baar", "din 3 4 baar"),
        ("a.b 9..8 .5 7.", "a b 9 8 5 7"),
        ("98,6 98-6", "98 6 98 6"),
    ],
)
def test_normalize_keeps_only_a_dot_between_two_digits(text, expected) -> None:
    assert normalize(text) == expected


@pytest.mark.parametrize("quote", ["temperature 98", "6 hai"])
def test_quote_cut_at_the_decimal_point_is_cleared(check, quote) -> None:
    assert_cleared(check("x", quote, "baby ka temperature 98.6 hai"), "quote_not_found")


def test_quote_without_decimal_in_recap_does_not_match_a_decimal_quote(check) -> None:
    assert_cleared(check("x", "temperature 98.6", "temperature 98 hai"), "quote_not_found")


@pytest.mark.parametrize(
    ("quote", "raw"),
    [
        ("98.6", "98.6"),
        ("98.6", "temperature 98.6."),
        ("98.6.", "temperature 98.6 hai"),
        ("तापमान ९८.६", "बच्चे का तापमान ९८.६ है"),
        ("तापमान 98.6", "बच्चे का तापमान ९८.६ है"),
    ],
)
def test_decimal_quote_matches(check, quote, raw) -> None:
    result = check("98.6", quote, raw)
    assert (result.status, result.warnings) == ("verified_exact", [])


@pytest.mark.parametrize(
    ("value", "quote"),
    [("98.6", "temperature 98"), ("98", "temperature 98.6"), ("6", "temperature 98.6")],
)
def test_number_check_compares_whole_decimals(check, value, quote) -> None:
    result = check(value, quote, quote)
    assert result.warnings == ["number_not_in_quote"]


def test_number_check_finds_a_decimal_stuck_to_a_unit(check) -> None:
    assert check("2.5 kg", "vajan 2.5kg", "vajan 2.5kg hai").warnings == []


# --- P1c: missing polarity ---


@pytest.mark.parametrize("field_key", ["mother_bleeding", "baby_danger_signs"])
def test_value_without_polarity_warns_on_a_polarity_field(check, field_key) -> None:
    result = check("bleeding present", "bleeding nahi hai", "bleeding nahi hai", field_key=field_key)
    assert (result.status, result.warnings) == ("verified_exact", ["polarity_missing"])
    gaps = find_gaps(VerifiedExtraction(**{field_key: result}), 14, {})
    assert [(g.field_key, g.kind) for g in gaps] == [(field_key, "needs_check")]


@pytest.mark.parametrize(
    ("value", "quote"), [(None, None), ("x", None), ("x", "never said this")]
)
def test_empty_or_cleared_polarity_field_does_not_warn(check, value, quote) -> None:
    result = check(value, quote, "bleeding nahi hai", field_key="mother_bleeding")
    assert result.value is None
    assert result.warnings == []


def test_non_polarity_field_without_polarity_does_not_warn(check) -> None:
    assert check("x", "naal sookhi", "naal sookhi", field_key="cord").warnings == []


# --- P1c: the negation window is a setting ---


@pytest.mark.parametrize(("window", "expected"), [(3, [NEGATION]), (2, [])])
def test_negation_window_comes_from_rules(check, rules, window, expected) -> None:
    rules["negation_window"] = window
    result = check("fever", "bachche ko bukhar", "bachche ko bukhar bilkul bhi nahi hai")
    assert result.warnings == expected


def test_negation_window_also_applies_before_the_quote(check, rules) -> None:
    raw = "nahi bilkul bhi bukhar"
    assert check("x", "bukhar", raw).warnings == [NEGATION]
    rules["negation_window"] = 2
    assert check("x", "bukhar", raw).warnings == []


def test_missing_negation_window_raises(check, rules) -> None:
    del rules["negation_window"]
    with pytest.raises(KeyError, match="negation_window"):
        check("x", "naal sookhi", "naal sookhi")


@pytest.mark.parametrize("window", ["3", 2.5, 3.0, None, True, 0, -1])
def test_bad_negation_window_raises(check, rules, window) -> None:
    rules["negation_window"] = window
    with pytest.raises(ValueError, match="negation_window"):
        check("x", "naal sookhi", "naal sookhi")


# --- P1c: more spellings of "no" ---


def test_quote_next_to_nai_warns(check) -> None:
    assert check("fever", "bachche ko bukhar", "bachche ko bukhar nai hai").warnings == [NEGATION]
