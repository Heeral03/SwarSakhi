"""Code verifier: checks that each quote the LLM returned is really in the recap.

A field that cannot be verified is cleared (value and quote set to None). Nothing is invented.
"""

import re
import unicodedata

from rapidfuzz import fuzz

from app.schemas import (
    FIELD_KEYS,
    ClearReason,
    ExtractedField,
    HBNCExtraction,
    VerifiedExtraction,
    VerifiedField,
)

MIN_QUOTE_CHARS = 3
MIN_FUZZY_CHARS = 12
FUZZY_THRESHOLD = 90

_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def normalize(text: str) -> str:
    """NFKC, lowercase, ASCII digits; keep only letters, marks and numbers, single-spaced.

    Marks (category M) are kept on purpose: Devanagari vowel signs are marks.
    Do not replace this with a `\\w` regex, which drops them.
    """
    text = unicodedata.normalize("NFKC", text).lower().translate(_DEVANAGARI_DIGITS)
    kept = (char if unicodedata.category(char)[0] in "LMN" else " " for char in text)
    return " ".join("".join(kept).split())


def _cleared(reason: ClearReason) -> VerifiedField:
    return VerifiedField(status="cleared", reason=reason)


def _numbers(normalized: str) -> set[str]:
    return set(re.findall(r"\d+", normalized))


def verify_field(field: ExtractedField, raw_text: str) -> VerifiedField:
    """Verify one field's quote against the recap.

    A blank value counts as no value, and a blank quote as no quote.
    """
    if field.value is None or not field.value.strip():
        return VerifiedField(status="empty")
    if field.quote is None or not field.quote.strip():
        return _cleared("no_quote")

    quote = normalize(field.quote)
    if len(quote) < MIN_QUOTE_CHARS:
        return _cleared("quote_too_short")

    recap = normalize(raw_text)
    if quote in recap:
        status = "verified_exact"
    elif (
        # A quote longer than the recap is rejected: partial_ratio would then look for
        # the recap inside the quote and accept extra words that were never said.
        MIN_FUZZY_CHARS <= len(quote) <= len(recap)
        and fuzz.partial_ratio(quote, recap) >= FUZZY_THRESHOLD
    ):
        status = "verified_fuzzy"
    else:
        return _cleared("quote_not_found")

    # Spoken numbers may be written in words, so a mismatch warns instead of clearing.
    warnings = []
    if not _numbers(normalize(field.value)) <= _numbers(quote):
        warnings.append("number_not_in_quote")

    return VerifiedField(value=field.value, quote=field.quote, status=status, warnings=warnings)


def verify_extraction(extraction: HBNCExtraction, raw_text: str) -> VerifiedExtraction:
    """Run verify_field on every field. The input is not changed."""
    return VerifiedExtraction(
        **{key: verify_field(getattr(extraction, key), raw_text) for key in FIELD_KEYS}
    )
