"""One saved visit, shown as five records. Plain code, no AI, and nothing is written.

The records are views of what was saved for this one visit. A blank is never filled from
another visit, a default or a guess: it says to fill it by hand. Only the next visit
(the schedule and open follow-ups) and the month's counts look beyond this visit.

The text is Hindi. TODO(verify) all of it: see docs/hindi_review.md.
"""

from datetime import date, tzinfo

from sqlmodel import Session, select

from app.models import FollowUp, Household, Visit, VisitField
from app.schemas import RecordBlock, VisitRecords
from app.services.annexure import Form, load_form
from app.services.extraction import DANGER_SIGN_FIELD
from app.services.monthly_summary import monthly_summary
from app.services.output_blocks import EMPTY, line_value
from app.services.records import local_time
from app.services.rules import FieldSpec, Rules, field_specs
from app.services.visits import visit_after

BY_HAND = "(हाथ से भरो)"
NOT_ON_THIS_DAY = "(इस दिन फॉर्म में नहीं)"
NO_NEXT_DATE = "अगली तारीख तय नहीं"
NO_OTHER_WORK = "ऐप में कोई और काम दर्ज नहीं"

_DANGER_WORDS = {"present": "हाँ", "absent": "नहीं"}

_COUNTS = (
    ("visits_done", "हो चुकी विज़िट"),
    ("babies_visited", "जिन बच्चों की विज़िट हुई"),
    ("danger_sign_present", "विज़िट जिनमें खतरे का निशान ‘है’ लिखा"),
    ("with_not_taken", "विज़िट जिनमें कोई ज़रूरी बात ‘नहीं लिया’"),
)


class _Saved:
    """The saved fields of one visit, as Hindi text."""

    def __init__(self, session: Session, visit: Visit, rules: Rules) -> None:
        self.rules = rules
        self.specs: dict[str, FieldSpec] = {spec.id: spec for spec in field_specs(rules)}
        query = select(VisitField).where(VisitField.visit_id == visit.id)
        self.rows = {row.field_key: row for row in session.exec(query)}

    def value(self, key: str) -> str | None:
        """What was saved for a field, or None when there is nothing."""
        line = line_value(self.rows.get(key), self.specs[key], self.rules, "hi")
        return None if line == EMPTY else line

    def label(self, key: str) -> str:
        return self.specs[key].label_hi

    def used(self, keys) -> list[str]:
        """These fields, in the rules order, that have something saved."""
        wanted = set(keys)
        return [key for key in self.specs if key in wanted and self.value(key) is not None]


def _day(value: date) -> str:
    return value.strftime("%d/%m/%Y")


def _baby_name(home: Household) -> str:
    name = home.baby_name or f"{home.mother_name} का बच्चा"
    return f"{name} (जुड़वाँ {home.twin_order})" if home.twin_order else name


def _block(key: str, title: str, text: str | None, sources: list[str], **more) -> RecordBlock:
    return RecordBlock(
        key=key, title_hi=title, status=more.pop("status", "generated"), text=text or None,
        sources=sources, copyable=bool(text), **more,
    )


def _form_line(saved: _Saved, form: Form, visit_day: int) -> RecordBlock:
    lines, used, off_day = [], set(), []
    for row in form.rows:
        key = row.field
        # The app holds one answer for all danger signs, so it never answers a single sign.
        if key is None or key == DANGER_SIGN_FIELD:
            text = BY_HAND
        elif row.days and visit_day not in row.days:
            text, off_day = NOT_ON_THIS_DAY, [*off_day, key]
        elif (value := saved.value(key)) is None:
            text = BY_HAND
        else:
            used.add(key)
            # An approximate mapping is not the form's question, so say what the app asked.
            text = f"{saved.label(key)}: {value}" if row.number in form.approximate else value
        lines.append(f"{row.number}. {row.item}: {text}")

    below = []
    if any(row.field == DANGER_SIGN_FIELD for row in form.rows):
        value = saved.value(DANGER_SIGN_FIELD)
        used |= {DANGER_SIGN_FIELD} if value else set()
        below.append(f"{saved.label(DANGER_SIGN_FIELD)} (सब लक्षणों का एक जवाब): {value or BY_HAND}")
    # A reading saved on a day the form does not ask it is still shown, below the form.
    for key in [*[k for k in off_day if saved.value(k)], *form.extras]:
        value = saved.value(key)
        used |= {key} if value else set()
        below.append(f"{saved.label(key)}: {value or BY_HAND}")
    if below:
        lines += ["", "फॉर्म की पंक्तियों से अलग, ऐप में दर्ज:", *below]

    unsure = [str(row.number) for row in form.rows if row.number in form.approximate and row.field in used
              and row.field != DANGER_SIGN_FIELD]
    notes = [] if form.checked else ["फॉर्म से मिलान अभी जाँचा नहीं"]
    notes += [f"पंक्ति {', '.join(unsure)} का मिलान पक्का नहीं"] if unsure else []
    return _block(
        "form_line", "फॉर्म की एंट्री", "\n".join(lines), saved.used(used),
        note_hi=" · ".join(notes) or None,
    )


def _diary_line(saved: _Saved, home: Household, visit: Visit, saved_on: date, coming) -> RecordBlock:
    danger = saved.rows.get(DANGER_SIGN_FIELD)
    if danger is not None and danger.source == "skipped":
        danger_word = saved.value(DANGER_SIGN_FIELD)
    else:
        danger_word = _DANGER_WORDS.get(danger.polarity if danger else None)
    following = f"विज़िट दिन {coming.visit_day}, {_day(coming.due_date)}" if coming else NO_NEXT_DATE
    parts = [
        _day(saved_on),
        _baby_name(home),
        f"विज़िट दिन {visit.visit_day}",
        f"वज़न: {saved.value('baby_weight') or BY_HAND}",
        f"तापमान: {saved.value('baby_temperature') or BY_HAND}",
        f"दूध: {saved.value('feeding') or BY_HAND}",
        f"खतरे के लक्षण: {danger_word or BY_HAND}",
        f"अगला: {following}",
    ]
    used = ["baby_weight", "baby_temperature", "feeding", *([DANGER_SIGN_FIELD] if danger_word else [])]
    return _block(
        "diary_line", "ASHA डायरी", " · ".join(parts), saved.used(used),
        status="draft", note_hi="फॉर्मेट जाँचा नहीं",
    )


def _history_entry(saved: _Saved, home: Household, visit: Visit, saved_on: date) -> RecordBlock:
    used = saved.used(saved.specs)
    lines = [f"{saved.label(key)}: {saved.value(key)}" for key in used]
    text = "\n".join([f"विज़िट दिन {visit.visit_day} · {_day(saved_on)} को सेव", *lines]) if lines else None
    return _block("history_entry", "बच्चे का इतिहास", text, used, link=f"/baby/{home.id}")


def _next_visit(session: Session, home: Household, saved_on: date, coming) -> RecordBlock:
    # Follow-ups do not record their visit, so older ones are left out by their date.
    # The next-visit row is the date above, not another piece of work.
    query = select(FollowUp).where(
        FollowUp.household_id == home.id, FollowUp.done == False,  # noqa: E712
        FollowUp.kind != "next_visit", FollowUp.due_date >= saved_on,
    ).order_by(FollowUp.due_date, FollowUp.id)
    work = [f"{item.note or item.kind} · {_day(item.due_date)}" for item in session.exec(query)]
    lines = [f"विज़िट दिन {coming.visit_day}: {_day(coming.due_date)}" if coming else NO_NEXT_DATE]
    lines += ["बाकी काम:", *work] if work else [NO_OTHER_WORK]
    return _block(
        "next_visit", "अगली विज़िट", "\n".join(lines), [],
        note_hi="आज तक की स्थिति · तारीख ऐप के विज़िट कार्यक्रम से",
    )


def _monthly_effect(
    session: Session, visit: Visit, saved_on: date, today: date, rules: Rules, zone: tzinfo | None
) -> RecordBlock:
    month = saved_on.strftime("%Y-%m")
    before, after = (
        monthly_summary(session, visit.asha_id, month, today, rules, zone, exclude_visit_id=excluded)
        for excluded in (visit.id, None)
    )
    lines = [f"महीना: {saved_on.strftime('%m/%Y')}", "इस विज़िट के बिना → इस विज़िट के साथ"]
    lines += [f"{label}: {getattr(before, name)} → {getattr(after, name)}" for name, label in _COUNTS]
    return _block(
        "monthly_effect", "इस महीने का काम", "\n".join(lines), [],
        note_hi="आज तक की गिनती · यह सरकारी रिपोर्ट नहीं है",
    )


def visit_records(
    session: Session, visit: Visit, home: Household, today: date, rules: Rules,
    zone: tzinfo | None = None,
) -> VisitRecords:
    """All five records, always in this order. Call only after checking the visit is hers.

    Raises FormFormatError when the form's format file cannot be used.
    """
    form = load_form(rules)
    saved = _Saved(session, visit, rules)
    saved_on = local_time(visit.saved_at, zone).date()
    coming = visit_after(session, home, visit.visit_day, today, rules)
    return VisitRecords(
        visit_id=visit.id,
        blocks=[
            _form_line(saved, form, visit.visit_day),
            _diary_line(saved, home, visit, saved_on, coming),
            _history_entry(saved, home, visit, saved_on),
            _next_visit(session, home, saved_on, coming),
            _monthly_effect(session, visit, saved_on, today, rules, zone),
        ],
    )
