"""Data-entry checks on number fields: a conflicting unit word, or a number far from usual.

They only add warnings. Nothing is converted, changed or cleared, and this is not a medical
judgement. The unit words and ranges come from the rules.
"""

import re
from decimal import Decimal, InvalidOperation

from app.services.rules import FieldSpec
from app.services.verifier import normalize

UNIT_MISMATCH = "unit_mismatch"
OUT_OF_RANGE = "number_out_of_range"


def _units_apart(text: str) -> list[str]:
    """Normalized tokens, with digits split from letters, so "2800g" is "2800" and "g"."""
    return re.findall(r"\d+(?:\.\d+)*|[^\d\s]+", normalize(text))


def _holds(tokens: list[str], phrase: list[str]) -> bool:
    return any(tokens[i : i + len(phrase)] == phrase for i in range(len(tokens) - len(phrase) + 1))


def _outside(number: str, low: float, high: float) -> bool:
    try:
        return not Decimal(str(low)) <= Decimal(number) <= Decimal(str(high))
    except InvalidOperation:  # for example "1.2.3": flag what cannot be read
        return True


def number_warnings(spec: FieldSpec, words: str, number: str | None) -> list[str]:
    """Warnings for one number field.

    Args:
        spec: The field's rules. Text fields get nothing.
        words: The quote, or what the ASHA dictated as a fix.
        number: The number being recorded, or None when there is none.
    """
    if spec.kind != "number":
        return []
    warnings = []
    tokens = _units_apart(words)
    if any(_holds(tokens, _units_apart(unit)) for unit in spec.conflict_unit_words):
        warnings.append(UNIT_MISMATCH)
    if number is not None and spec.plausible_range and _outside(number, *spec.plausible_range):
        warnings.append(OUT_OF_RANGE)
    return warnings
