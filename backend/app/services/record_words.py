"""Saved fields as Hindi or English, for the five records and the form PDF. Plain code.

Everything here is the app's own wording, in one language at a time. Her own words are never
translated or changed: they are kept apart and shown in quotation marks after a caption.

TODO(verify) all the Hindi: see docs/hindi_review.md.
"""

import json
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from sqlmodel import Session, select

from app.models import Household, Visit, VisitField
from app.services.extraction import DANGER_SIGN_FIELD
from app.services.names import Lang, household_names
from app.services.output_blocks import words_agree
from app.services.rules import FieldSpec, Rules, field_specs

TEXT: dict[str, dict[str, str]] = {
    "hi": {
        "pdf.na": "लागू नहीं",
        "pdf.written": "लिखा हुआ",
        "pdf.who": "किसने भरा",
        "pdf.by_asha": "ASHA ने भरा",
        "pdf.by_speech": "बोली हुई बात से",
        "pdf.action_item": "क्या किया गया",
        "pdf.added_note": "जोड़ी गई टिप्पणी",
        "na": "लागू नहीं",
        "unit.meals": "बार",
        "unit.pads": "पैड",
        "check.danger": "आपने खतरे के निशान 'नहीं' चुना था, पर यहाँ 'हाँ' है। जाँचो।",
        "check.number": "{label}: {number}। यह संख्या जाँचो।",
        "title.summary": "आपने क्या बोला",
        "not_said": "नहीं बोला",
        "more_one": "{count} और बात ‘बच्चे का इतिहास’ में है",
        "more_many": "{count} और बातें ‘बच्चे का इतिहास’ में हैं",
        "title.diary_line": "ASHA डायरी",
        "title.history_entry": "बच्चे का इतिहास",
        "title.next_visit": "अगली विज़िट",
        "title.monthly_effect": "इस महीने का काम",
        "by_hand": "(हाथ से भरो)",
        "no_next_date": "अगली तारीख तय नहीं",
        "no_other_work": "ऐप में कोई और काम दर्ज नहीं",
        "work": "बाकी काम",
        "yes": "हाँ",
        "no": "नहीं",
        "not_taken": "नहीं लिया",
        "chosen": "आपने चुना",
        "added": "आशा ने जोड़ा",
        "your_words": "आपके शब्द",
        "baby_of": "{mother} का बच्चा",
        "twin": "{name} (जुड़वाँ {order})",
        "visit_day": "विज़िट दिन {day}",
        "saved_line": "विज़िट दिन {day} · {date} को सेव",
        "one_answer": "सभी संकेतों का एक जवाब",
        "date": "तारीख",
        "baby": "बच्चा",
        "day": "विज़िट दिन",
        "weight": "वज़न",
        "temperature": "तापमान",
        "feeding": "दूध पिलाना",
        "danger": "खतरे के लक्षण",
        "next": "अगली विज़िट",
        "month": "महीना",
        "without": "इस विज़िट के बिना",
        "with": "इस विज़िट के साथ",
        "late": "देर हो गई, तारीख {date}",
        "group.A": "माँ से पूछो",
        "group.B": "माँ की जाँच",
        "group.C": "बच्चे की जाँच",
        "group.D": "संक्रमण के संकेत और आगे का काम",
        "visits_done": "हो चुकी विज़िट",
        "babies_visited": "जिन बच्चों की विज़िट हुई",
        "danger_sign_present": "विज़िट जिनमें खतरे का निशान ‘है’ लिखा",
        "with_not_taken": "विज़िट जिनमें कोई ज़रूरी बात ‘नहीं लिया’",
        "note.unchecked": "फॉर्म से मिलान अभी जाँचा नहीं",
        "pdf.title": "गृह भ्रमण प्रपत्र (माँ और नवजात की जाँच)",
        "pdf.mother": "माँ",
        "pdf.born": "जन्म की तारीख",
        "pdf.village": "गाँव",
        "pdf.asha": "ASHA का नाम",
        "pdf.place": "प्रसव की जगह",
        "pdf.place.home": "घर",
        "pdf.place.institutional": "अस्पताल",
        "pdf.item": "बात",
        "pdf.day": "दिन {day}",
        "pdf.check": "सुपरवाइज़र जाँच",
        "pdf.note": "टिप्पणी {number}",
        "pdf.notes": "टिप्पणियाँ",
        "pdf.note_head": "टिप्पणी",
        "pdf.other": "ऐप में दर्ज बाकी जानकारी",
        "pdf.recorded": "क्या दर्ज है",
        "pdf.follow_up": "आगे का काम",
        "pdf.nothing": "कुछ दर्ज नहीं",
        "pdf.trainer": "प्रशिक्षक / फ़ैसिलिटेटर का नाम",
        "pdf.footer": "ASHA की पुष्टि की हुई जानकारी से बना। सरकारी फॉर्म नहीं।",
        "note.diary": "फॉर्मेट जाँचा नहीं",
        "note.next": "आज तक की स्थिति · तारीख ऐप के विज़िट कार्यक्रम से",
        "note.month": "आज तक की गिनती · यह सरकारी रिपोर्ट नहीं है",
    },
    "en": {
        "pdf.na": "NA",
        "pdf.written": "Written",
        "pdf.who": "Filled by",
        "pdf.by_asha": "ASHA filled this in",
        "pdf.by_speech": "From what was said",
        "pdf.action_item": "What was done",
        "pdf.added_note": "Added note",
        "na": "Does not apply",
        "unit.meals": "times",
        "unit.pads": "pads",
        "check.danger": "You chose ‘No’ for danger signs, but here it is ‘Yes’. Please check.",
        "check.number": "{label}: {number}. Please check this number.",
        "title.summary": "What you said",
        "not_said": "Not said",
        "more_one": "{count} more item is in ‘Baby's history’",
        "more_many": "{count} more items are in ‘Baby's history’",
        "title.diary_line": "ASHA diary",
        "title.history_entry": "Baby's history",
        "title.next_visit": "Next visit",
        "title.monthly_effect": "This month's work",
        "by_hand": "(fill by hand)",
        "no_next_date": "Next date not decided",
        "no_other_work": "No other work is recorded in the app",
        "work": "Work left",
        "yes": "Yes",
        "no": "No",
        "not_taken": "Not taken",
        "chosen": "you chose this",
        "added": "added by ASHA",
        "your_words": "In your words",
        "baby_of": "{mother}'s baby",
        "twin": "{name} (twin {order})",
        "visit_day": "Visit day {day}",
        "saved_line": "Visit day {day} · saved {date}",
        "one_answer": "one answer for all signs",
        "date": "Date",
        "baby": "Baby",
        "day": "Visit day",
        "weight": "Weight",
        "temperature": "Temperature",
        "feeding": "Feeding",
        "danger": "Danger signs",
        "next": "Next visit",
        "month": "Month",
        "without": "Without this visit",
        "with": "With this visit",
        "late": "Late, date {date}",
        "group.A": "Ask the mother",
        "group.B": "Examination of mother",
        "group.C": "Examination of baby",
        "group.D": "Signs of sepsis and follow-up",
        "visits_done": "Visits done",
        "babies_visited": "Babies visited",
        "danger_sign_present": "Visits with a danger sign recorded as Yes",
        "with_not_taken": "Visits with a needed item ‘Not taken’",
        "note.unchecked": "Not yet compared with the form",
        "pdf.title": "Home Visit Form (Examination of Mother and Newborn)",
        "pdf.mother": "Mother",
        "pdf.born": "Birth date",
        "pdf.village": "Village",
        "pdf.asha": "Name of ASHA",
        "pdf.place": "Place of delivery",
        "pdf.place.home": "Home",
        "pdf.place.institutional": "Institution",
        "pdf.item": "Item",
        "pdf.day": "Day {day}",
        "pdf.check": "Supervisor check",
        "pdf.note": "note {number}",
        "pdf.notes": "Notes",
        "pdf.note_head": "Note",
        "pdf.other": "Other information recorded in the app",
        "pdf.recorded": "Recorded",
        "pdf.follow_up": "Follow-up",
        "pdf.nothing": "Nothing recorded",
        "pdf.trainer": "Name of Trainer/Facilitator",
        "pdf.footer": "Made from information the ASHA confirmed. Not a government form.",
        "note.diary": "Format not checked",
        "note.next": "As of today · date from the app's visit schedule",
        "note.month": "Count as of today · not a government report",
    },
}

_MONTHS = {
    "hi": ("जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्तूबर",
           "नवंबर", "दिसंबर"),
    "en": ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"),
}
_UNITS = {"hi": {"kg": "किग्रा"}, "en": {}}
# Plainer names than the rules file has. The rules file is not changed.
_LABELS = {"activity": {"hi": "बच्चे की हलचल और रोना", "en": "Baby's movement and cry"}}
_YES_NO = {"present": "yes", "absent": "no"}


def say(lang: Lang, key: str, **values) -> str:
    return TEXT[lang][key].format(**values)


def long_date(value: date, lang: Lang) -> str:
    """"29 नवंबर 2026" or "29 Nov 2026"."""
    return f"{value.day} {_MONTHS[lang][value.month - 1]} {value.year}"


def month_name(value: date, lang: Lang) -> str:
    return f"{_MONTHS[lang][value.month - 1]} {value.year}"


def baby_name(session: Session, home: Household, lang: Lang) -> str:
    names = household_names(session, home, lang)
    name = names["display_name"] or say(lang, "baby_of", mother=names["mother_display_name"])
    return say(lang, "twin", name=name, order=home.twin_order) if home.twin_order else name


def quoted(words: str, tag: str | None = None) -> str:
    return f"“{words}”" + (f" ({tag})" if tag else "")


def answer_words(row, value: str | None, lang: Lang) -> str | None:
    """An answer she entered for a form row, as shown. Her text is not translated."""
    if value is None or row.answer_type == "text":
        return value
    if row.answer_type == "number":
        unit = {"a_meals": "unit.meals", "a_pads": "unit.pads"}.get(row.key)
        return f"{value} {say(lang, unit)}" if unit else value
    return say(lang, value)


@dataclass(frozen=True)
class Value:
    """What was saved for one field."""

    answer: str | None = None  # in the app's words: yes or no, a number with its unit, not taken
    words: tuple[tuple[str, str | None], ...] = ()  # her words, each with a mark or None

    def quotes(self) -> str | None:
        return "; ".join(quoted(words, tag) for words, tag in self.words) or None


def _one_line(words: str | None) -> str:
    return " ".join((words or "").split())


class Saved:
    """The saved fields of one visit, in one language."""

    def __init__(self, session: Session, visit: Visit, rules: Rules, lang: Lang) -> None:
        self.rules, self.lang = rules, lang
        self.specs: dict[str, FieldSpec] = {spec.id: spec for spec in field_specs(rules)}
        query = select(VisitField).where(VisitField.visit_id == visit.id)
        self.rows = {row.field_key: row for row in session.exec(query)}

    def label(self, key: str) -> str:
        spec = self.specs[key]
        if key in _LABELS:
            return _LABELS[key][self.lang]
        return spec.label_hi if self.lang == "hi" else spec.label

    def value(self, key: str) -> Value | None:
        """None when nothing was saved. Nothing is filled in that was not saved."""
        row, spec = self.rows.get(key), self.specs[key]
        if row is None:
            return None
        if row.source == "skipped":
            return Value(say(self.lang, "not_taken"))
        if key in self.rules["polarity_fields"] and row.polarity:
            return self._yes_no(key, row)
        if spec.kind == "number":
            # Only the number is written. Her other words stay in the saved record.
            unit = _UNITS[self.lang].get(spec.unit, spec.unit)
            return Value(f"{row.number} {unit}".strip()) if row.number else None
        words = _one_line(row.value)
        return Value(words=((words, None),)) if words else None

    def _yes_no(self, key: str, row: VisitField) -> Value | None:
        known = _YES_NO.get(row.polarity)
        answer = say(self.lang, known) if known else None
        words = []
        if said := _one_line(row.value).rstrip(" .।!,"):
            if not known or words_agree(row, self.rules):
                words.append((said, None))
        if known and not words:
            answer = f"{answer} ({say(self.lang, 'chosen')})"
        if key == DANGER_SIGN_FIELD:
            words += [(_one_line(sign), say(self.lang, "added")) for sign in json.loads(row.added_signs or "[]")]
        return Value(answer, tuple(words)) if answer or words else None

    def danger_answer(self) -> str | None:
        """Only yes, no or not taken."""
        row = self.rows.get(DANGER_SIGN_FIELD)
        if row is None:
            return None
        if row.source == "skipped":
            return say(self.lang, "not_taken")
        known = _YES_NO.get(row.polarity)
        return say(self.lang, known) if known else None

    def number_words(self, key: str) -> str | None:
        """What she said for a number. Not shown once she typed another number over it: the
        old words would then say something else."""
        row, spec = self.rows.get(key), self.specs[key]
        if row is None or spec.kind != "number":
            return None
        said = None
        if row.source in ("ai_verified", "accepted_flagged"):
            said = _one_line(row.quote)
        elif row.source == "dictated_fix" and row.value != row.number:
            said = _one_line(row.value)
        return quoted(said) if said else None

    def used(self, keys: Iterable[str]) -> list[str]:
        """These fields, in the rules order, that have something saved."""
        wanted = set(keys)
        return [key for key in self.specs if key in wanted and self.value(key) is not None]
