"""Form questions the ASHA answers herself, after saving a visit. Plain code, no AI.

These are kept apart from the visit's fields: in their own column, marked as entered by the
ASHA, and never written over anything that was taken from her recap. Only rows the format
file marks as answerable can be answered. Every set, change and clear writes an audit row.
"Not asked" is not stored.
"""

import json
import re
import threading
import unicodedata
from datetime import datetime

from sqlmodel import Session

from app.models import Visit
from app.services import audit
from app.services.annexure import EXTRA_NOTE, Form, FormRow
from app.services.registration import _LONG_NUMBER

MAX_TEXT = 200
_CHOICES = {"yes_no": ("yes", "no"), "yes_no_na": ("yes", "no", "na")}
_NUMBER = re.compile(r"[0-9]{1,3}(\.[0-9]{1,2})?")
# The unit of each number row, by its key. The words for it are in record_words.py.
UNITS = {"a_meals": "meals", "a_pads": "pads"}
# TODO(verify) chosen by the team to catch typing mistakes. They are not medical limits, and a
# number outside them is still saved.
RANGES = {"a_meals": (0, 10), "a_pads": (0, 20)}

# One server process: two answers sent together cannot lose one of them.
_writing = threading.Lock()


class BadAnswer(Exception):
    def __init__(self, key: str, problem: str) -> None:
        super().__init__(problem)
        self.detail = [{"field": key, "problem": problem}]


def answerable(form: Form) -> list[FormRow]:
    return [row for row in form.rows if row.answerable]


def answers_of(visit: Visit) -> dict[str, dict]:
    return {entry["key"]: entry for entry in json.loads(visit.form_answers or "[]")}


def warnings_for(key: str, value: str | None) -> list[str]:
    """A plain range check on a number. It only flags."""
    if value is None or key not in RANGES:
        return []
    low, high = RANGES[key]
    return [] if low <= float(value) <= high else ["number_out_of_range"]


def _checked(key: str, kind: str, typed: str | None) -> str | None:
    """The value to store, or None for "not asked". Text is only trimmed."""
    text = (typed or "").strip()
    if not text or text == "not_asked":
        return None
    if kind in _CHOICES:
        if text not in _CHOICES[kind]:
            raise BadAnswer(key, "bad_choice")
    elif kind == "number":
        text = "".join(str(unicodedata.digit(c)) if c.isdecimal() else c for c in text)
        if not _NUMBER.fullmatch(text):
            raise BadAnswer(key, "not_a_number")
    elif len(text) > MAX_TEXT:
        raise BadAnswer(key, "too_long")
    elif _LONG_NUMBER.search(text):  # a phone, bank or ID number is not collected
        raise BadAnswer(key, "has_long_number")
    return text


def set_answer(
    session: Session, visit: Visit, form: Form, key: str, typed: str | None, now: datetime
) -> str | None:
    """Set or clear one answer. Call only after checking the visit is hers."""
    kinds = {row.key: row.answer_type for row in answerable(form)} | {EXTRA_NOTE: "text"}
    if key not in kinds:
        raise BadAnswer(key, "unknown_key")
    value = _checked(key, kinds[key], typed)
    with _writing:
        session.refresh(visit)
        answers = answers_of(visit)
        old = answers.get(key, {}).get("value")
        if value == old:
            return value
        if value is None:
            del answers[key]
        else:
            answers[key] = {"key": key, "value": value, "by": "asha", "time": now.isoformat()}
            if key in UNITS:
                answers[key]["unit"] = UNITS[key]
        visit.form_answers = json.dumps(list(answers.values()), ensure_ascii=False) if answers else None
        session.add(visit)
        audit.log(
            session, visit.id, "form_answer_set" if value is not None else "form_answer_cleared",
            {"key": key, "old": old, "new": value, "by": "asha", "time": now.isoformat(),
             "warnings": warnings_for(key, value)},
            asha_id=visit.asha_id, household_id=visit.household_id,
        )
        session.commit()
    return value
