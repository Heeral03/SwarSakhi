"""Tidying text for print, by fixed rules. No AI.

Only spacing, list markers and doubled closing punctuation change. No word is rephrased,
translated, added or moved. The database keeps what was typed or said.
"""

import re

# A hyphen or dash is a list marker only with a space after it, so "-5" stays.
_MARKER = re.compile(r"^(?:[-–—](?=\s)|[•*·▪●‣◦])\s*")
_PUNCTUATION = ".।॥!?,;:"
_DOUBLED_END = re.compile(rf"([{_PUNCTUATION}])(?:\s*[{_PUNCTUATION}])+$")


def _without_markers(line: str) -> str:
    line = line.strip()
    while found := _MARKER.match(line):
        line = line[found.end():]
    return line


def clean_text(text: str) -> str:
    """Trimmed, on one line with single spaces, without leading list markers, and with only the
    first of several closing punctuation marks."""
    lines = (_without_markers(line) for line in text.splitlines())
    joined = " ".join(" ".join(lines).split())
    return _DOUBLED_END.sub(r"\1", joined)
