"""The one place numbers are read from words. Used by extraction, dictated fixes and confirm."""

import re
from decimal import Decimal, InvalidOperation

from app.services.verifier import normalize


def read_numbers(text: str) -> list[str]:
    """Numbers in the order said, as ASCII text. Uses the verifier's normalization."""
    return re.findall(r"\d+(?:\.\d+)*", normalize(text))


def _same_number_key(number: str) -> Decimal | str:
    try:
        return Decimal(number)  # "3.2" and "3.20" are one number
    except InvalidOperation:  # for example "1.2.3"
        return number


def distinct_numbers(numbers: list[str]) -> list[str]:
    """Each different number once, in the order first said."""
    unique: dict[Decimal | str, str] = {}
    for number in numbers:
        unique.setdefault(_same_number_key(number), number)
    return list(unique.values())
