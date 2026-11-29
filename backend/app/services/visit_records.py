"""One saved visit: what she said, and four records made from it. Plain code, no AI, and
nothing is written.

The records are views of what was saved for this one visit. A blank is never filled from
another visit, a default or a guess: it says to fill it by hand. Only the next visit
(the schedule and open follow-ups) and the month's counts look beyond this visit.

Each reply is in one language; her own words are left as she said them (record_words.py).
"""

from datetime import date, tzinfo

from sqlmodel import Session, select

from app.models import FollowUp, Household, Visit
from app.config import get_settings
from app.schemas import (
    FormQuestion,
    RecordBlock,
    RecordLine,
    RecordSection,
    StillToFill,
    SummaryCard,
    VisitRecords,
)
from app.services.annexure import EXTRA_NOTE, Form, FormRow, load_form
from app.services.form_answers import UNITS, answerable, answers_of, warnings_for
from app.services.extraction import DANGER_SIGN_FIELD
from app.services.monthly_summary import monthly_summary
from app.services.record_words import Lang, Saved, Value, answer_words, baby_name, long_date, month_name, quoted, say
from app.services.records import local_time
from app.services.rules import Rules
from app.services.visits import visit_after

_COUNTS = ("visits_done", "babies_visited", "danger_sign_present", "with_not_taken")
# Card 1 of the result page.
MAIN_ROWS = ("baby_weight", "baby_temperature", "feeding", "cord", DANGER_SIGN_FIELD, "mother_bleeding")
MAX_ROWS = 8


def _copy_line(line: RecordLine) -> str:
    if line.compare:
        return f"{line.label}: {line.compare[0]} → {line.compare[1]}"
    words = (f"{line.words_caption}: {line.words}" if line.words_caption else line.words) if line.words else None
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


def _blank(saved: Saved, label: str, key: str = "by_hand") -> RecordLine:
    return RecordLine(label=label, value=say(saved.lang, key), blank=True)


def _field_line(saved: Saved, label: str, key: str) -> RecordLine:
    value = saved.value(key)
    return _saved_line(saved, label, value) if value else _blank(saved, label)


def _summary(saved: Saved) -> SummaryCard:
    """The main rows, saved or not, then other filled ones, up to MAX_ROWS. A value that does
    not fit is counted, never silently left out."""
    keys = [*MAIN_ROWS, *(key for key in saved.used(saved.specs) if key not in MAIN_ROWS)]
    lines = []
    for key in keys[:MAX_ROWS]:
        value = saved.value(key)
        if value is None:
            lines.append(_blank(saved, saved.label(key), "not_said"))
            continue
        # A number's own saved value holds no words, so her words come from the recap quote.
        words = value.quotes() or saved.number_words(key)
        lines.append(RecordLine(label=saved.label(key), value=value.answer, words=words))
    more = len(keys) - len(lines)
    note = say(saved.lang, "more_one" if more == 1 else "more_many", count=more) if more else None
    return SummaryCard(
        title=say(saved.lang, "title.summary"), lines=lines, more=more, more_note=note,
        text=copy_text([RecordSection(lines=lines)]),
    )


def _in_asking_order(form: Form) -> list[FormRow]:
    """Form order. While there is a limit, the rows marked Demo come first."""
    demo_first = get_settings().FORM_QUESTION_LIMIT > 0
    return sorted(answerable(form), key=lambda row: (demo_first and not row.demo, row.number))


def _questions(form: Form, answers: dict, lang: Lang) -> list[FormQuestion]:
    found = []
    for row in _in_asking_order(form):
        value = answers.get(row.key, {}).get("value")
        found.append(FormQuestion(
            key=row.key, type=row.answer_type, group=say(lang, f"group.{row.group}"),
            label=row.label_hi if lang == "hi" else row.label_en,
            unit=say(lang, f"unit.{UNITS[row.key]}") if row.key in UNITS else None,
            answer=value, answer_words=answer_words(row, value, lang),
        ))
    return found


def _checks(saved: Saved, form: Form, answers: dict) -> list[str]:
    """Things for her to look at. Nothing is changed and nothing is judged."""
    lang, lines = saved.lang, []
    danger = saved.rows.get(DANGER_SIGN_FIELD)
    one_says_yes = any(
        row.group == "D" and not row.is_action and answers.get(row.key, {}).get("value") == "yes"
        for row in answerable(form)
    )
    if one_says_yes and danger is not None and danger.source != "skipped" and danger.polarity == "absent":
        lines.append(say(lang, "check.danger"))
    for row in answerable(form):
        value = answers.get(row.key, {}).get("value")
        if row.answer_type == "number" and warnings_for(row.key, value):
            label = row.label_hi if lang == "hi" else row.label_en
            lines.append(say(lang, "check.number", label=label, number=value))
    return lines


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
    """The summary, the other records and the form questions. Call only after checking the
    visit is hers. Raises FormFormatError when the form's format file cannot be used."""
    form = load_form(rules)
    answers = answers_of(visit)
    questions = _questions(form, answers, lang)
    limit = get_settings().FORM_QUESTION_LIMIT
    unanswered = [question for question in questions if question.answer is None]
    short = {question.key for question in (questions[:limit] if limit > 0 else questions)}
    saved = Saved(session, visit, rules, lang)
    saved_on = local_time(visit.saved_at, zone).date()
    coming = visit_after(session, home, visit.visit_day, today, rules)
    return VisitRecords(
        visit_id=visit.id,
        saved_on=saved_on,
        summary=_summary(saved),
        still_to_fill=[StillToFill(**q.model_dump(include={"key", "label", "type"})) for q in unanswered],
        ask_now=[question.key for question in unanswered if question.key in short],
        questions=questions,
        extra_note=answers.get(EXTRA_NOTE, {}).get("value"),
        checks=_checks(saved, form, answers),
        blocks=[
            _diary_line(session, saved, home, visit, saved_on, today, coming),
            _history_entry(saved, home, visit, saved_on),
            _next_visit(session, saved, home, saved_on, today, coming),
            _monthly_effect(session, saved, visit, saved_on, today, zone),
        ],
    )
