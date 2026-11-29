"""Names and villages: comparing them, and showing them in the language asked for.

A name is stored as typed. A second spelling exists only where someone typed it (or the seed
wrote it for invented people). Nothing is transliterated, and nothing here changes what is
stored.
"""

import unicodedata
from typing import Literal

from sqlmodel import Session

from app.models import Asha, Household, Mother

Lang = Literal["hi", "en"]


def same_name(name: str) -> str:
    """For finding the same name twice. Dictation may add a full stop."""
    folded = " ".join(unicodedata.normalize("NFC", name).casefold().split())
    return folded.rstrip(" .।!,?")


def pick(stored: str, hi: str | None, en: str | None, lang: Lang) -> str:
    """The spelling for this language, else the one name that is stored."""
    return (hi if lang == "hi" else en) or stored


def script_pair(typed: str, other: str) -> tuple[str | None, str | None]:
    """(Hindi, English) from the name box and the "other script" box. Without the second
    there is no pair: the one stored name is used for both."""
    if not typed or not other:
        return None, None
    devanagari = any("\u0900" <= char <= "\u097f" for char in typed)
    return (typed, other) if devanagari else (other, typed)


def village_pair(asha: Asha, village: str) -> tuple[str | None, str | None]:
    """Both spellings, only when it is the ASHA's own village."""
    if same_name(village) != same_name(asha.village_or_ward):
        return None, None
    return asha.village_hi, asha.village_en


def person(record: Asha | Mother, lang: Lang) -> str:
    return pick(record.name, record.name_hi, record.name_en, lang)


def mother_village(mother: Mother, lang: Lang) -> str:
    return pick(mother.village, mother.village_hi, mother.village_en, lang)


def asha_village(asha: Asha, lang: Lang) -> str:
    return pick(asha.village_or_ward, asha.village_hi, asha.village_en, lang)


def household_names(session: Session, home: Household, lang: Lang) -> dict[str, str]:
    """The three names a reply about a baby shows. The baby's is empty when none was given."""
    mother = session.get(Mother, home.mother_id) if home.mother_id else None
    # Her profile's spellings are used only while it is the same name as on this baby.
    hers = mother is not None and same_name(mother.name) == same_name(home.mother_name)
    return {
        "display_name": pick(home.baby_name, home.name_hi, home.name_en, lang) if home.baby_name else "",
        "mother_display_name": person(mother, lang) if hers else home.mother_name,
        "display_village": pick(home.village, home.village_hi, home.village_en, lang),
    }
