"""Sentence snapping for text fields.

The model may pick a span that drops a word which changes the meaning ("zyada"). So the
value shown is the whole sentence that holds the verified quote, copied from the recap.
The quote is kept unchanged for the audit log.
"""

from typing import NamedTuple

from app.schemas import Polarity, VerifiedField
from app.services.rules import Rules
from app.services.sentences import count_boundaries
from app.services.verifier import (
    NEGATION_WARNING,
    POLARITY_WARNINGS,
    find_quote,
    negation_words,
    normalize,
    polarity_warnings,
    tokenize_recap,
)

MIN_BOUNDARIES = 2
MAX_UNPUNCTUATED_CHARS = 150


class Passage(NamedTuple):
    text: str  # copied from the recap
    tokens: list[str]


def can_snap(recap_text: str) -> bool:
    """False for a long recap with too little punctuation to know where sentences end."""
    return (
        count_boundaries(recap_text) >= MIN_BOUNDARIES
        or len(recap_text.strip()) <= MAX_UNPUNCTUATED_CHARS
    )


def quote_passages(quote: str, recap_text: str) -> list[Passage]:
    """The sentence(s) around each place the quote occurs. Repeats of the same words count once."""
    recap = tokenize_recap(recap_text)
    quote_tokens = normalize(quote).split()
    passages: dict[tuple[str, ...], Passage] = {}
    for start in find_quote(quote_tokens, recap):
        first = recap.sentence_of[start]
        last = recap.sentence_of[start + len(quote_tokens) - 1]
        text = recap_text[recap.spans[first][0] : recap.spans[last][1]].strip()
        tokens = normalize(text).split()
        passages.setdefault(tuple(tokens), Passage(text, tokens))
    return list(passages.values())


def snap_text_field(
    field: VerifiedField,
    polarity: Polarity | None,
    is_polarity: bool,
    recap_text: str,
    rules: Rules,
) -> VerifiedField:
    """Set the value of a verified text field to its sentence and re-run the meaning checks.

    The negation and polarity warnings are replaced: the sentence is now what is recorded,
    so a negation word inside it is part of it, and words beyond it are in another sentence.
    A field that did not pass quote verification is returned unchanged.
    """
    if field.status != "verified_exact":
        return field
    if not can_snap(recap_text):
        return field.model_copy(update={"warnings": [*field.warnings, "not_snapped"]})

    passages = quote_passages(field.quote, recap_text)
    warnings = [w for w in field.warnings if w not in (NEGATION_WARNING, *POLARITY_WARNINGS)]
    if len(passages) > 1:
        # The code cannot tell which one was meant, so the ASHA sees all of them.
        warnings.append("quote_in_multiple_sentences")
    if is_polarity:
        negations = negation_words(rules)
        found = [w for p in passages for w in polarity_warnings(polarity, p.tokens, negations)]
        warnings.extend(dict.fromkeys(found))
    return field.model_copy(
        update={"value": " ".join(p.text for p in passages), "warnings": warnings}
    )
