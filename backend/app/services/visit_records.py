"""One saved visit, shown as five records. Plain code, no AI, and nothing is written.

The records are views of what was saved for this one visit. A blank is never filled from
another visit, a default or a guess: it says to fill it by hand. Only the next visit
(the schedule and open follow-ups) and the month's counts look beyond this visit.

Each reply is in one language; her own words are left as she said them (record_words.py).
"""

from datetime import date, tzinfo

from sqlmodel import Session, select

from app.models import FollowUp, Household, Visit
from app.schemas import RecordBlock, RecordLine, RecordSection, VisitRecords
from app.services.annexure import Form, load_form
from app.services.extraction import DANGER_SIGN_FIELD
from app.services.monthly_summary import monthly_summary
from app.services.record_words import Lang, Saved, Value, baby_name, long_date, month_name, quoted, say
from app.services.records import local_time
from app.services.rules import Rules
from app.services.visits import visit_after

_COUNTS = ("visits_done", "babies_visited", "danger_sign_present", "with_not_taken")


def _copy_line(line: RecordLine) -> str:
    if line.compare:
        return f"{line.label}: {line.compare[0]} → {line.compare[1]}"
    words = f"{line.words_caption}: {line.words}" if line.words else None
    return f"{line.label}: {' · '.join(part for part in (line.value, words) if part)}"


def copy_text(sections: list[RecordSection]) -> str:
    """The card as text. It is made from the very lines the card shows, so they cannot differ."""
    parts = []
    for section in sections:
        lines = [section.heading] if section.heading else []
        lines += [" → ".join(section.columns)] if section.columns else []
        parts.append("\n".join(lines + [_copy_line(line) for line in section.lines]))
    return "\n\n".join(parts)


def _block(
    saved: Saved, key: str, sections: list[RecordSection], sources: list[str], *,
    status: str = "generated", **more,
) -> RecordBlock:
    text = copy_text(sections) or None
    return RecordBlock(
        key=key, title=say(saved.lang, f"title.{key}"), status=status, text=text, sections=sections,
        sources=sources, source_labels=[saved.label(source) for source in sources],
        copyable=bool(text), **more,
    )


def _line(label: str, value: str) -> RecordLine:
    return RecordLine(label=label, value=value)


def _saved_line(saved: Saved, label: str, value: Value) -> RecordLine:
    """A saved value: the app's answer and, apart from it, her words."""
    return RecordLine(
        label=label, value=value.answer, words=value.quotes(),
        words_caption=say(saved.lang, "your_words") if value.words else None,
    )


def _blank(saved: Saved, label: str, key: str = "by_hand", *, hand: bool = False) -> RecordLine:
    return RecordLine(label=label, value=say(saved.lang, key), blank=True, hand=hand)


def _field_line(saved: Saved, label: str, key: str) -> RecordLine:
    value = saved.value(key)
    return _saved_line(saved, label, value) if value else _blank(saved, label)


def _form_line(saved: Saved, form: Form, visit_day: int) -> RecordBlock:
    lang = saved.lang
    groups: dict[str, list[RecordLine]] = {}
    used, off_day = set(), []
    for row in form.rows:
        key = row.field
        label = f"{row.number}. {row.label_hi if lang == 'hi' else row.label_en}"
        # The app holds one answer for all danger signs, so it never answers a single sign.
        if key is None or key == DANGER_SIGN_FIELD:
            line = _blank(saved, label, hand=True)
        elif row.days and visit_day not in row.days:
            off_day.append(key)
            line = _blank(saved, label, "not_this_day")
        elif (value := saved.value(key)) is None:
            line = _blank(saved, label, hand=True)
        else:
            used.add(key)
            line = _saved_line(saved, label, value)
            if row.number in form.approximate:
                # An approximate mapping is not the form's question, so say what the app asked.
                line.label = f"{label} [{saved.label(key)}]"
        groups.setdefault(row.group, []).append(line)

    sections = []
    for group, lines in groups.items():
        count = sum(line.hand for line in lines)
        title = say(lang, "hand_one" if count == 1 else "hand_many", count=count) if count else None
        sections.append(RecordSection(
            heading=f"{group}. {say(lang, f'group.{group}')}", lines=lines, hand_title=title
        ))

    # What the app holds that no row of the form takes: only what was saved. A reading saved
    # on a day the form does not ask it belongs here too, so it is not lost.
    first = [DANGER_SIGN_FIELD] if any(row.field == DANGER_SIGN_FIELD for row in form.rows) else []
    apart = []
    for key in dict.fromkeys([*first, *form.extras, *off_day]):
        if value := saved.value(key):
            used.add(key)
            label = saved.label(key)
            if key == DANGER_SIGN_FIELD:
                label = f"{label} ({say(lang, 'one_answer')})"
            apart.append(_saved_line(saved, label, value))
    if apart:
        sections.append(RecordSection(heading=say(lang, "apart"), lines=apart))

    unsure = [str(row.number) for row in form.rows if row.number in form.approximate and row.field in used
              and row.field != DANGER_SIGN_FIELD]
    notes = [] if form.checked else [say(lang, "note.unchecked")]
    notes += [say(lang, "note.unsure", rows=", ".join(unsure))] if unsure else []
    return _block(saved, "form_line", sections, saved.used(used), note=" · ".join(notes) or None)


def _due_words(coming, today: date, lang: Lang) -> str:
    """A date that is today or already past is never shown as a plain date."""
    shown = long_date(coming.due_date, lang)
    return say(lang, "late", date=shown) if coming.due_date <= today else shown


def _diary_line(
    session: Session, saved: Saved, home: Household, visit: Visit, saved_on: date, today: date, coming
) -> RecordBlock:
    lang = saved.lang
    danger = saved.danger_answer()
    following = say(lang, "no_next_date")
    if coming:
        following = f"{say(lang, 'visit_day', day=coming.visit_day)}, {_due_words(coming, today, lang)}"
    lines = [
        _line(say(lang, "date"), long_date(saved_on, lang)),
        _line(say(lang, "baby"), baby_name(session, home, lang)),
        _line(say(lang, "day"), str(visit.visit_day)),
        _field_line(saved, say(lang, "weight"), "baby_weight"),
        _field_line(saved, say(lang, "temperature"), "baby_temperature"),
        _field_line(saved, say(lang, "feeding"), "feeding"),
        _line(say(lang, "danger"), danger) if danger else _blank(saved, say(lang, "danger")),
        _line(say(lang, "next"), following),
    ]
    used = ["baby_weight", "baby_temperature", "feeding", *([DANGER_SIGN_FIELD] if danger else [])]
    return _block(
        saved, "diary_line", [RecordSection(lines=lines)], saved.used(used),
        status="draft", note=say(lang, "note.diary"),
    )


def _history_entry(saved: Saved, home: Household, visit: Visit, saved_on: date) -> RecordBlock:
    used = saved.used(saved.specs)
    heading = say(saved.lang, "saved_line", day=visit.visit_day, date=long_date(saved_on, saved.lang))
    lines = [_saved_line(saved, saved.label(key), saved.value(key)) for key in used]
    sections = [RecordSection(heading=heading, lines=lines)] if lines else []
    return _block(saved, "history_entry", sections, used, link=f"/baby/{home.id}")


def _next_visit(
    session: Session, saved: Saved, home: Household, saved_on: date, today: date, coming
) -> RecordBlock:
    lang = saved.lang
    # Follow-ups do not record their visit, so older ones are left out by their date.
    # The next-visit row is the date above, not another piece of work.
    query = select(FollowUp).where(
        FollowUp.household_id == home.id, FollowUp.done == False,  # noqa: E712
        FollowUp.kind != "next_visit", FollowUp.due_date >= saved_on,
    ).order_by(FollowUp.due_date, FollowUp.id)
    lines = [
        _line(say(lang, "visit_day", day=coming.visit_day), _due_words(coming, today, lang))
        if coming else _line(say(lang, "next"), say(lang, "no_next_date"))
    ]
    work = [
        RecordLine(label=say(lang, "work"), value=long_date(item.due_date, lang),
                   words=quoted(item.note or item.kind), words_caption=say(lang, "your_words"))
        for item in session.exec(query)
    ]
    lines += work or [_line(say(lang, "work"), say(lang, "no_other_work"))]
    return _block(saved, "next_visit", [RecordSection(lines=lines)], [], note=say(lang, "note.next"))


def _monthly_effect(
    session: Session, saved: Saved, visit: Visit, saved_on: date, today: date, zone: tzinfo | None
) -> RecordBlock:
    lang = saved.lang
    month = saved_on.strftime("%Y-%m")
    before, after = (
        monthly_summary(session, visit.asha_id, month, today, saved.rules, zone, exclude_visit_id=excluded)
        for excluded in (visit.id, None)
    )
    section = RecordSection(
        heading=f"{say(lang, 'month')}: {month_name(saved_on, lang)}",
        columns=[say(lang, "without"), say(lang, "with")],
        lines=[
            RecordLine(label=say(lang, name), compare=[str(getattr(before, name)), str(getattr(after, name))])
            for name in _COUNTS
        ],
    )
    return _block(saved, "monthly_effect", [section], [], note=say(lang, "note.month"))


def visit_records(
    session: Session, visit: Visit, home: Household, today: date, rules: Rules,
    zone: tzinfo | None = None, *, lang: Lang = "hi",
) -> VisitRecords:
    """All five records, always in this order. Call only after checking the visit is hers.

    Raises FormFormatError when the form's format file cannot be used.
    """
    form = load_form(rules)
    saved = Saved(session, visit, rules, lang)
    saved_on = local_time(visit.saved_at, zone).date()
    coming = visit_after(session, home, visit.visit_day, today, rules)
    return VisitRecords(
        visit_id=visit.id,
        blocks=[
            _form_line(saved, form, visit.visit_day),
            _diary_line(session, saved, home, visit, saved_on, today, coming),
            _history_entry(saved, home, visit, saved_on),
            _next_visit(session, saved, home, saved_on, today, coming),
            _monthly_effect(session, saved, visit, saved_on, today, zone),
        ],
    )
