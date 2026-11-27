import pytest

from app.schemas import FIELD_KEYS, ExtractedField
from app.services.verifier import normalize, verify_extraction, verify_field


def check(value: str | None, quote: str | None, raw: str):
    return verify_field(ExtractedField(value=value, quote=quote), raw)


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


def test_exact_match() -> None:
    result = check("sookhi", "naal sookhi hai", "aaj naal sookhi hai aur sab theek")
    assert result.status == "verified_exact"
    assert (result.value, result.quote) == ("sookhi", "naal sookhi hai")
    assert result.reason is None
    assert result.warnings == []


def test_match_differing_only_in_case_and_punctuation() -> None:
    result = check("dry", "Naal sookhi hai.", "naal, SOOKHI hai")
    assert result.status == "verified_exact"
    assert result.quote == "Naal sookhi hai."  # the original quote is kept


def test_hinglish_in_roman_script() -> None:
    raw = "Bachcha aaj theek hai, doodh achhe se pee raha hai, mummy ko zyada bleeding nahi hai."
    result = check("doodh pee raha hai", "doodh achhe se pee raha hai", raw)
    assert result.status == "verified_exact"


def test_devanagari_with_vowel_signs() -> None:
    raw = "आज घर गई थी। बच्चे को बुखार नहीं है, दूध पी रहा है।"
    result = check("बुखार नहीं", "बच्चे को बुखार नहीं है", raw)
    assert result.status == "verified_exact"


def test_fuzzy_match_on_long_quote_with_one_wrong_character() -> None:
    raw = "aaj bachcha doodh achhe se pee raha hai aur so raha hai"
    result = check("feeding well", "doodh achhe se pee rahe hai", raw)
    assert result.status == "verified_fuzzy"
    assert result.value == "feeding well"


def test_fuzzy_match_not_allowed_on_short_quote() -> None:
    # "naal geeli" is 10 characters and scores 90 against "naal geeki", but is under 12.
    assert_cleared(check("wet", "naal geeli", "aaj naal geeki"), "quote_not_found")


def test_fuzzy_not_used_when_quote_is_longer_than_recap() -> None:
    # partial_ratio would score 100 here and accept words that were never said.
    result = check("x", "bukhar nahi hai aur bachcha doodh pee raha hai", "bukhar nahi hai")
    assert_cleared(result, "quote_not_found")


def test_invented_quote_is_cleared() -> None:
    result = check("dry", "cord is completely dry", "bachcha so raha hai, doodh pee raha hai")
    assert_cleared(result, "quote_not_found")


@pytest.mark.parametrize("value", [None, "", "   "])
def test_null_or_blank_value_is_empty(value) -> None:
    result = check(value, "naal sookhi hai", "naal sookhi hai")
    assert result.status == "empty"
    assert (result.value, result.quote, result.reason) == (None, None, None)


@pytest.mark.parametrize("quote", [None, "", "   "])
def test_value_without_quote_is_cleared(quote) -> None:
    assert_cleared(check("dry", quote, "naal sookhi hai"), "no_quote")


@pytest.mark.parametrize("quote", ["ok", "a.", "!!!"])
def test_short_quote_is_cleared(quote) -> None:
    assert_cleared(check("fine", quote, "ok a !!! sab ok"), "quote_too_short")


def test_number_not_in_quote_warns_but_keeps_value() -> None:
    result = check("2.5 kg", "vajan dhai kilo hai", "bachche ka vajan dhai kilo hai")
    assert result.status == "verified_exact"
    assert result.value == "2.5 kg"
    assert result.warnings == ["number_not_in_quote"]


def test_number_in_quote_has_no_warning() -> None:
    result = check("98.6", "temperature 98.6 hai", "baby ka temperature 98.6 hai")
    assert result.warnings == []


def test_part_of_a_longer_number_does_not_count() -> None:
    result = check("9", "temperature 98 hai", "temperature 98 hai")
    assert result.warnings == ["number_not_in_quote"]


def test_devanagari_digits_match_ascii_digits() -> None:
    result = check("3 kg", "वजन ३ किलो है", "बच्चे का वजन 3 किलो है")
    assert result.status == "verified_exact"
    assert result.warnings == []


def test_verify_extraction_runs_every_field(make_extraction) -> None:
    extraction = make_extraction(
        cord=("sookhi", "naal sookhi hai"),
        eyes=("saaf", "aankhen bilkul saaf hain"),
    )
    verified = verify_extraction(extraction, "naal sookhi hai")
    assert verified.cord.status == "verified_exact"
    assert_cleared(verified.eyes, "quote_not_found")
    assert all(getattr(verified, key).status == "empty" for key in FIELD_KEYS if key not in ("cord", "eyes"))


def test_verify_extraction_does_not_mutate_input(make_extraction) -> None:
    extraction = make_extraction(cord=("dry", "never said this at all"))
    before = extraction.model_copy(deep=True)
    verify_extraction(extraction, "naal sookhi hai")
    assert extraction == before
