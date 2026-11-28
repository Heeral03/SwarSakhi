"""Sentence boundaries in a recap. The negation guard and quote snapping both use this."""

TERMINATORS = frozenset(".?!।\n")


def _is_terminator(text: str, i: int) -> bool:
    if text[i] not in TERMINATORS:
        return False
    # The "." in 2.8 or 98.6 is part of a number.
    between_digits = 0 < i < len(text) - 1 and text[i - 1].isdecimal() and text[i + 1].isdecimal()
    return not (text[i] == "." and between_digits)


def _boundaries(text: str) -> list[int]:
    """Where each boundary ends. A run like "...\\n\\n" is one boundary."""
    ends = []
    i = 0
    while i < len(text):
        if not _is_terminator(text, i):
            i += 1
            continue
        while i < len(text) and (text[i].isspace() or _is_terminator(text, i)):
            i += 1
        ends.append(i)
    return ends


def count_boundaries(text: str) -> int:
    return len(_boundaries(text))


def split_sentences(text: str) -> list[tuple[int, int]]:
    """(start, end) offsets of each sentence, end punctuation included.

    Pieces with no letters or numbers are left out.
    """
    edges = [0, *_boundaries(text), len(text)]
    return [
        (start, end)
        for start, end in zip(edges, edges[1:])
        if any(char.isalnum() for char in text[start:end])
    ]
