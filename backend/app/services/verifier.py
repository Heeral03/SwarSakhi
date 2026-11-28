"""Code verifier: checks that each quote the LLM returned is really in the recap.

It fails closed. A quote that cannot be matched word for word is cleared (value and quote set
to None). A match that may not mean what it seems to is kept and given a warning, which the
gap rules turn into a "needs_check" flag. Nothing is invented.
"""

import re
import unicodedata
from typing import NamedTuple

from app.schemas import (
    FIELD_KEYS,
    ClearReason,
    ExtractedField,
    HBNCExtraction,
    Polarity,
    VerifiedExtraction,
    VerifiedField,
)
from app.services.rules import Rules, load_rules
from app.services.sentences import split_sentences

MIN_QUOTE_CHARS = 3
NEGATION_WARNING = "negation_next_to_quote"
# Polarity fields only. Snapping keeps these two: it does not recompute them.
NEXT_SENTENCE_WARNING = "negation_in_next_sentence"
OTHER_CLAUSE_WARNING = "negation_in_other_clause"
POLARITY_WARNINGS = (
    "polarity_missing",
    "polarity_absent_without_negation",
    "polarity_present_with_negation",
)

_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def _is_decimal_point(text: str, i: int) -> bool:
    return text[i] == "." and 0 < i < len(text) - 1 and text[i - 1].isdecimal() and text[i + 1].isdecimal()


def normalize(text: str) -> str:
    """NFKC, lowercase, ASCII digits; keep only letters, marks and numbers, single-spaced.

    A "." between two digits is also kept, so "98.6" stays one token.
    Marks (category M) are kept on purpose: Devanagari vowel signs are marks.
    Do not replace this with a `\\w` regex, which drops them.
    """
    text = unicodedata.normalize("NFKC", text).lower().translate(_DEVANAGARI_DIGITS)
    kept = (
        char if unicodedata.category(char)[0] in "LMN" or _is_decimal_point(text, i) else " "
        for i, char in enumerate(text)
    )
    return " ".join("".join(kept).split())


def negation_words(rules: Rules) -> set[str]:
    # A missing key raises KeyError: a config mistake must not switch the guard off.
    words = rules["negation_words"]
    if not all(isinstance(word, str) for word in words):
        raise ValueError("negation_words must all be text; quote words like \"no\" in the YAML")
    return {normalize(word) for word in words}


def negation_window(rules: Rules) -> int:
    if "negation_window" not in rules:
        raise KeyError("negation_window is missing from the rules")
    window = rules["negation_window"]
    # type() rather than isinstance(): True is an int. Below 1 would switch the guard off.
    if type(window) is not int or window < 1:
        raise ValueError(f"negation_window must be a whole number of 1 or more, got {window!r}")
    return window


def _word_list(rules: Rules, key: str) -> set[str]:
    if key not in rules:
        raise KeyError(f"{key} is missing from the rules")
    words = rules[key]
    if not (isinstance(words, list) and words and all(isinstance(word, str) for word in words)):
        raise ValueError(f"{key} must be a list of words")
    normalized = {normalize(word) for word in words}
    # Matching is word by word, so an entry of zero or several words would never match.
    if any(len(word.split()) != 1 for word in normalized):
        raise ValueError(f"each {key} entry must be exactly one word")
    return normalized


def clause_breaks(rules: Rules) -> set[str]:
    return _word_list(rules, "clause_breaks")


def clause_fillers(rules: Rules) -> set[str]:
    return _word_list(rules, "clause_fillers")


def _polarity_fields(rules: Rules) -> set[str]:
    fields = set(rules["polarity_fields"])
    if unknown := fields - set(FIELD_KEYS):
        raise ValueError(f"unknown polarity_fields: {sorted(unknown)}")
    return fields


class TokenizedRecap(NamedTuple):
    tokens: list[str]
    sentence_of: list[int]  # the sentence index of each token
    spans: list[tuple[int, int]]  # each sentence's offsets in the recap


def tokenize_recap(raw_text: str) -> TokenizedRecap:
    spans = split_sentences(raw_text)
    tokens: list[str] = []
    sentence_of: list[int] = []
    for index, (start, end) in enumerate(spans):
        words = normalize(raw_text[start:end]).split()
        tokens.extend(words)
        sentence_of.extend([index] * len(words))
    return TokenizedRecap(tokens, sentence_of, spans)


def find_quote(quote_tokens: list[str], recap: TokenizedRecap) -> list[int]:
    """Every start index where the quote is a contiguous run of recap tokens."""
    size = len(quote_tokens)
    return [i for i in range(len(recap.tokens) - size + 1) if recap.tokens[i : i + size] == quote_tokens]


def polarity_warnings(polarity: Polarity | None, tokens: list[str], negations: set[str]) -> list[str]:
    """Cross-check "present"/"absent" against the negation words in `tokens`."""
    negated = bool(negations.intersection(tokens))
    if polarity is None:
        return ["polarity_missing"]
    if polarity == "absent" and not negated:
        return ["polarity_absent_without_negation"]
    if polarity == "present" and negated:
        return ["polarity_present_with_negation"]
    return []


def _clause_ids(sentences: list[str], breaks: set[str]) -> list[int | None]:
    """A clause number for each token of the sentences, or None for a break word.

    Clauses end at a comma, at a break word and at a sentence end.
    """
    ids: list[int | None] = []
    clause = 0
    for sentence in sentences:
        for piece in unicodedata.normalize("NFKC", sentence).split(","):
            for token in normalize(piece).split():
                if token in breaks:
                    ids.append(None)
                    clause += 1
                else:
                    ids.append(clause)
            clause += 1
    return ids


def _negation_in_other_clause(
    raw_text: str, recap: TokenizedRecap, start: int, end: int, negations: set[str], breaks: set[str]
) -> bool:
    """Is there a no-word in the quote's sentence(s), in a clause the quote does not touch?"""
    first, last = recap.sentence_of[start], recap.sentence_of[end - 1]
    sentences = [raw_text[a:b] for a, b in recap.spans[first : last + 1]]
    ids = _clause_ids(sentences, breaks)
    offset = recap.sentence_of.index(first)  # recap position of ids[0]
    quoted = range(start - offset, end - offset)
    own = {ids[i] for i in quoted} - {None}
    return any(
        recap.tokens[offset + i] in negations and i not in quoted and clause not in own
        for i, clause in enumerate(ids)
    )


def negation_beside(
    recap: TokenizedRecap, start: int, end: int, window: int, negations: set[str]
) -> bool:
    """Is there a no-word within `window` tokens outside recap.tokens[start:end], same sentence?"""
    first, last = recap.sentence_of[start], recap.sentence_of[end - 1]
    before = (i for i in range(max(0, start - window), start) if recap.sentence_of[i] == first)
    after = (
        i for i in range(end, min(len(recap.tokens), end + window)) if recap.sentence_of[i] == last
    )
    return any(recap.tokens[i] in negations for i in (*before, *after))


def _next_sentence_starts_with_negation(recap: TokenizedRecap, end: int, negations: set[str]) -> bool:
    after = recap.sentence_of[end - 1] + 1
    if after >= len(recap.spans):
        return False
    return recap.tokens[recap.sentence_of.index(after)] in negations


def _cleared(reason: ClearReason) -> VerifiedField:
    return VerifiedField(status="cleared", reason=reason)


def _numbers(normalized: str) -> set[str]:
    """Whole numbers, decimals included. Found inside tokens too, as in "2.5kg"."""
    return set(re.findall(r"\d+(?:\.\d+)*", normalized))


def verify_field(
    field: ExtractedField,
    raw_text: str,
    rules: Rules | None = None,
    *,
    field_key: str | None = None,
) -> VerifiedField:
    """Verify one field's quote against the recap.

    A blank value counts as no value, and a blank quote as no quote.

    Args:
        field: One field of the LLM output.
        raw_text: The ASHA's recap, exactly as dictated.
        rules: Rules dict; rules/hbnc.yaml is loaded when None.
        field_key: The form field name. The polarity check runs only when it is given
            and listed in `polarity_fields`. verify_extraction always gives it.
    """
    rules = load_rules() if rules is None else rules
    negations = negation_words(rules)
    window = negation_window(rules)
    polarity_fields = _polarity_fields(rules)
    breaks = clause_breaks(rules)

    if field.value is None or not field.value.strip():
        return VerifiedField(status="empty")
    if field.quote is None or not field.quote.strip():
        return _cleared("no_quote")

    quote = normalize(field.quote)
    if len(quote) < MIN_QUOTE_CHARS:
        return _cleared("quote_too_short")

    quote_tokens = quote.split()
    recap = tokenize_recap(raw_text)
    starts = find_quote(quote_tokens, recap)
    if not starts:  # also covers a quote longer than the recap
        return _cleared("quote_not_found")

    warnings = []
    # Spoken numbers may be written in words, so a mismatch warns instead of clearing.
    if not _numbers(normalize(field.value)) <= _numbers(quote):
        warnings.append("number_not_in_quote")

    # Tokens just outside the quote, at every place it occurs, within the same sentence.
    if any(
        negation_beside(recap, start, start + len(quote_tokens), window, negations)
        for start in starts
    ):
        warnings.append(NEGATION_WARNING)

    if field_key in polarity_fields:
        warnings.extend(polarity_warnings(field.polarity, quote_tokens, negations))
        # Flag only, whatever the polarity says: the no-word may or may not belong here.
        places = [(start, start + len(quote_tokens)) for start in starts]
        if any(
            _negation_in_other_clause(raw_text, recap, start, end, negations, breaks)
            for start, end in places
        ):
            warnings.append(OTHER_CLAUSE_WARNING)
        if any(_next_sentence_starts_with_negation(recap, end, negations) for _, end in places):
            warnings.append(NEXT_SENTENCE_WARNING)

    return VerifiedField(
        value=field.value, quote=field.quote, status="verified_exact", warnings=warnings
    )


def verify_extraction(
    extraction: HBNCExtraction, raw_text: str, rules: Rules | None = None
) -> VerifiedExtraction:
    """Run verify_field on every field. The input is not changed."""
    rules = load_rules() if rules is None else rules
    return VerifiedExtraction(
        **{
            key: verify_field(getattr(extraction, key), raw_text, rules, field_key=key)
            for key in FIELD_KEYS
        }
    )
