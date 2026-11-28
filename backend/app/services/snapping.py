"""Clause snapping for text fields.

The model may pick a span that drops a word which changes the meaning ("zyada"), so the
value is widened from the quote to the edges of its clause. A whole sentence can hold two
facts ("... nahi hai aur haan, maa ka temperature 98.6 hai"), and each value goes into one
form box. The quote is kept unchanged for the audit log.
"""

import re
import unicodedata
from typing import NamedTuple

from app.schemas import Polarity, VerifiedField
from app.services.rules import Rules
from app.services.sentences import count_boundaries
from app.services.verifier import (
    NEGATION_WARNING,
    POLARITY_WARNINGS,
    TokenizedRecap,
    clause_breaks,
    clause_fillers,
    find_quote,
    negation_beside,
    negation_window,
    negation_words,
    normalize,
    polarity_warnings,
    tokenize_recap,
)

MIN_BOUNDARIES = 2
MAX_UNPUNCTUATED_CHARS = 150
MIN_CLAUSE_TOKENS = 2
# A marker needs a space after it, so "-2" and "खाने-पीने" are left alone.
_LIST_MARKER = re.compile(r"(?m)^[ \t]*(?:[-•*–][ \t]+)+")


def strip_list_marker(text: str) -> str:
    """Remove "- ", "• ", "* " or "– " from the start of each line, for text shown or copied.

    Wispr Flow sometimes types a recap as a list. The recap and the quote are never changed.
    """
    return _LIST_MARKER.sub("", text).strip()


class Passage(NamedTuple):
    text: str  # copied from the recap
    tokens: list[str]
    start: int  # position in the recap's tokens
    end: int


class _Word(NamedTuple):
    token: str
    start: int  # offsets in the sentence text
    end: int


def can_snap(recap_text: str) -> bool:
    """False for a long recap with too little punctuation to know where sentences end."""
    return (
        count_boundaries(recap_text) >= MIN_BOUNDARIES
        or len(recap_text.strip()) <= MAX_UNPUNCTUATED_CHARS
    )


def _between_digits(text: str, i: int) -> bool:
    return 0 < i < len(text) - 1 and text[i - 1].isdecimal() and text[i + 1].isdecimal()


def _locate_words(sentence: str) -> list[_Word] | None:
    """Where each normalized token sits in the sentence. None if they cannot be lined up."""
    in_word = [
        unicodedata.category(char)[0] in "LMN" or (char == "." and _between_digits(sentence, i))
        for i, char in enumerate(sentence)
    ]
    words: list[_Word] = []
    start = None
    for i, inside in enumerate([*in_word, False]):
        if inside and start is None:
            start = i
        elif not inside and start is not None:
            words.extend(_Word(token, start, i) for token in normalize(sentence[start:i]).split())
            start = None
    # Some symbols turn into letters when normalized. Then the positions cannot be trusted.
    return words if [w.token for w in words] == normalize(sentence).split() else None


def _comma_break(sentence: str, left: _Word, right: _Word) -> bool:
    gap = unicodedata.normalize("NFKC", sentence[left.end : right.start])
    if "," not in gap:
        return False
    inside_number = gap == "," and _between_digits(sentence, left.end)  # 2,5
    return not inside_number


def _clause_range(
    sentence: str, words: list[_Word], start: int, end: int, breaks: set[str], fillers: set[str]
) -> tuple[int, int] | None:
    """The word range of the clause(s) holding words[start:end]. None means use the sentence."""
    ids: list[int | None] = []
    clause = 0
    for i, word in enumerate(words):
        if i and _comma_break(sentence, words[i - 1], word):
            clause += 1
        if word.token in breaks:
            ids.append(None)  # a break word belongs to no clause, so it is left off the edges
            clause += 1
        else:
            ids.append(clause)

    touched = {ids[i] for i in range(start, end)} - {None}
    if not touched:
        return None
    members = [i for i, number in enumerate(ids) if number in touched]
    low, high = min(members[0], start), max(members[-1] + 1, end)
    while low < start and words[low].token in fillers:  # never past the start of the quote
        low += 1
    if high - low < MIN_CLAUSE_TOKENS or (low, high) == (0, len(words)):
        return None
    return low, high


def _passage(
    recap_text: str,
    recap: TokenizedRecap,
    start: int,
    end: int,
    breaks: set[str],
    fillers: set[str],
) -> Passage:
    """The text to show for the quote at recap.tokens[start:end]."""
    first, last = recap.sentence_of[start], recap.sentence_of[end - 1]
    sentence_start = recap.sentence_of.index(first)
    if first == last:
        sentence = recap_text[recap.spans[first][0] : recap.spans[first][1]]
        words = _locate_words(sentence)
        if words is not None:
            found = _clause_range(
                sentence, words, start - sentence_start, end - sentence_start, breaks, fillers
            )
            if found is not None:
                low, high = found
                text = sentence[words[low].start : words[high - 1].end]
                if sentence[words[high - 1].end :].lstrip().startswith("?"):
                    text += "?"  # a question mark changes the meaning
                return Passage(
                    strip_list_marker(text), recap.tokens[sentence_start + low : sentence_start + high],
                    sentence_start + low, sentence_start + high,
                )
    # The quote crosses sentences, or the clause cannot be used: whole sentence(s).
    sentence_end = len(recap.sentence_of) - recap.sentence_of[::-1].index(last)
    text = recap_text[recap.spans[first][0] : recap.spans[last][1]].strip()
    return Passage(
        strip_list_marker(text), recap.tokens[sentence_start:sentence_end], sentence_start, sentence_end
    )


def quote_passages(quote: str, recap_text: str, rules: Rules) -> list[Passage]:
    """One passage for each place the quote occurs, in order."""
    recap = tokenize_recap(recap_text)
    quote_tokens = normalize(quote).split()
    breaks, fillers = clause_breaks(rules), clause_fillers(rules)
    return [
        _passage(recap_text, recap, start, start + len(quote_tokens), breaks, fillers)
        for start in find_quote(quote_tokens, recap)
    ]


def full_sentences(quote: str, recap_text: str) -> str:
    """The whole sentence(s) around every place the quote occurs. Repeats count once."""
    recap = tokenize_recap(recap_text)
    quote_tokens = normalize(quote).split()
    found: dict[str, str] = {}
    for start in find_quote(quote_tokens, recap):
        first = recap.sentence_of[start]
        last = recap.sentence_of[start + len(quote_tokens) - 1]
        text = strip_list_marker(recap_text[recap.spans[first][0] : recap.spans[last][1]])
        found.setdefault(normalize(text), text)
    return " ".join(found.values())


def distinct_text(passages: list[Passage]) -> str:
    """The passages' text. Repeats of the same words count once."""
    unique: dict[tuple[str, ...], str] = {}
    for passage in passages:
        unique.setdefault(tuple(passage.tokens), passage.text)
    return " ".join(unique.values())


def snap_text_field(
    field: VerifiedField,
    polarity: Polarity | None,
    is_polarity: bool,
    recap_text: str,
    rules: Rules,
) -> VerifiedField:
    """Set the value of a verified text field to its clause and re-run the meaning checks.

    The negation and polarity warnings are redone with the clause as the quote. A no-word
    inside the clause is now part of the value. One just outside it, in the same sentence,
    is not, so it is flagged. A field that did not pass quote verification is unchanged.
    """
    if field.status != "verified_exact":
        return field
    if not can_snap(recap_text):
        return field.model_copy(
            update={"value": strip_list_marker(field.value), "warnings": [*field.warnings, "not_snapped"]}
        )

    passages = quote_passages(field.quote, recap_text, rules)
    warnings = [w for w in field.warnings if w not in (NEGATION_WARNING, *POLARITY_WARNINGS)]
    negations = negation_words(rules)

    recap = tokenize_recap(recap_text)
    window = negation_window(rules)
    if any(negation_beside(recap, p.start, p.end, window, negations) for p in passages):
        warnings.append(NEGATION_WARNING)

    distinct = {tuple(p.tokens): p for p in passages}.values()
    if len(distinct) > 1:
        # The code cannot tell which one was meant, so the ASHA sees all of them.
        warnings.append("quote_in_multiple_sentences")
    if is_polarity:
        found = [w for p in distinct for w in polarity_warnings(polarity, p.tokens, negations)]
        warnings.extend(dict.fromkeys(found))
    return field.model_copy(update={"value": distinct_text(passages), "warnings": warnings})
