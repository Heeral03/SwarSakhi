"""One saved visit, shown as five records. Plain code, no AI, and nothing is written.

The records are views of what was saved for this one visit. A blank is never filled from
another visit, a default or a guess: it says to fill it by hand. Only the next visit
(the schedule and open follow-ups) and the month's counts look beyond this visit.

Each reply is in one language; her own words are left as she said them (record_words.py).
"""

from datetime import date, tzinfo

from sqlmodel import Session, select

from app.models import FollowUp, Household, Visit
from app.schemas import RecordBlock, VisitRecords
from app.services.annexure import Form, load_form
from app.services.extraction import DANGER_SIGN_FIELD
from app.services.monthly_summary import monthly_summary
from app.services.record_words import Lang, Saved, baby_name, long_date, month_name, quoted, say
from app.services.records import local_time
from app.services.rules import Rules
from app.services.visits import visit_after

_COUNTS = ("visits_done", "babies_visited", "danger_sign_present", "with_not_taken")


def _block(
    saved: Saved, key: str, text: str | None, sources: list[str], *, status: str = "generated", **more
) -> RecordBlock:
    return RecordBlock(
        key=key, title=say(saved.lang, f"title.{key}"), status=status, text=text or None,
        sources=sources, source_labels=[saved.label(source) for source in sources],
        copyable=bool(text), **more,
    )


def _written(saved: Saved, key: str) -> str | None:
    value = saved.value(key)
    return value.text(saved.lang) if value else None


def _form_line(saved: Saved, form: Form, visit_day: int) -> RecordBlock:
    lang = saved.lang
    by_hand = say(lang, "by_hand")
    lines, used, off_day = [], set(), []
    for row in form.rows:
        key = row.field
        # The app holds one answer for all danger signs, so it never answers a single sign.
        if key is None or key == DANGER_SIGN_FIELD:
            text = by_hand
        elif row.days and visit_day not in row.days:
            text, off_day = say(lang, "not_this_day"), [*off_day, key]
        elif (value := _written(saved, key)) is None:
            text = by_hand
        else:
            used.add(key)
            # An approximate mapping is not the form's question, so say what the app asked.
            text = f"{saved.label(key)}: {value}" if row.number in form.approximate else value
        lines.append(f"{row.number}. {row.item if lang == 'en' else row.item_hi}: {text}")

    below = []
    if any(row.field == DANGER_SIGN_FIELD for row in form.rows):
        value = _written(saved, DANGER_SIGN_FIELD)
        used |= {DANGER_SIGN_FIELD} if value else set()
        below.append(f"{saved.label(DANGER_SIGN_FIELD)} ({say(lang, 'one_answer')}): {value or by_hand}")
    # A reading saved on a day the form does not ask it is still shown, below the form.
    for key in [*[k for k in off_day if _written(saved, k)], *form.extras]:
        value = _written(saved, key)
        used |= {key} if value else set()
        below.append(f"{saved.label(key)}: {value or by_hand}")
    if below:
        lines += ["", f"{say(lang, 'apart')}:", *below]

    unsure = [str(row.number) for row in form.rows if row.number in form.approximate and row.field in used
              and row.field != DANGER_SIGN_FIELD]
    notes = [] if form.checked else [say(lang, "note.unchecked")]
    notes += [say(lang, "note.unsure", rows=", ".join(unsure))] if unsure else []
    return _block(
        saved, "form_line", "\n".join(lines), saved.used(used), note=" · ".join(notes) or None
    )


def _following(coming, lang: Lang) -> str:
    if not coming:
        return say(lang, "no_next_date")
    return f"{say(lang, 'visit_day', day=coming.visit_day)}, {long_date(coming.due_date, lang)}"


def _diary_line(saved: Saved, home: Household, visit: Visit, saved_on: date, coming) -> RecordBlock:
    lang = saved.lang
    by_hand = say(lang, "by_hand")
    danger = saved.danger_answer()
    parts = [
        ("date", long_date(saved_on, lang)),
        ("baby", baby_name(home, lang)),
        ("day", str(visit.visit_day)),
        ("weight", _written(saved, "baby_weight") or by_hand),
        ("temperature", _written(saved, "baby_temperature") or by_hand),
        ("feeding", _written(saved, "feeding") or by_hand),
        ("danger", danger or by_hand),
        ("next", _following(coming, lang)),
    ]
    used = ["baby_weight", "baby_temperature", "feeding", *([DANGER_SIGN_FIELD] if danger else [])]
    return _block(
        saved, "diary_line", " · ".join(f"{say(lang, key)}: {value}" for key, value in parts),
        saved.used(used), status="draft", note=say(lang, "note.diary"),
    )


def _history_entry(saved: Saved, home: Household, visit: Visit, saved_on: date) -> RecordBlock:
    used = saved.used(saved.specs)
    lines = [f"{saved.label(key)}: {_written(saved, key)}" for key in used]
    first = say(saved.lang, "saved_line", day=visit.visit_day, date=long_date(saved_on, saved.lang))
    text = "\n".join([first, *lines]) if lines else None
    return _block(saved, "history_entry", text, used, link=f"/baby/{home.id}")


def _next_visit(session: Session, saved: Saved, home: Household, saved_on: date, coming) -> RecordBlock:
    lang = saved.lang
    # Follow-ups do not record their visit, so older ones are left out by their date.
    # The next-visit row is the date above, not another piece of work.
    query = select(FollowUp).where(
        FollowUp.household_id == home.id, FollowUp.done == False,  # noqa: E712
        FollowUp.kind != "next_visit", FollowUp.due_date >= saved_on,
    ).order_by(FollowUp.due_date, FollowUp.id)
    work = [f"{quoted(item.note or item.kind)} · {long_date(item.due_date, lang)}" for item in session.exec(query)]
    first = (
        f"{say(lang, 'visit_day', day=coming.visit_day)}: {long_date(coming.due_date, lang)}"
        if coming else say(lang, "no_next_date")
    )
    lines = [first, *([f"{say(lang, 'work')}:", *work] if work else [say(lang, "no_other_work")])]
    return _block(saved, "next_visit", "\n".join(lines), [], note=say(lang, "note.next"))


def _monthly_effect(
    session: Session, saved: Saved, visit: Visit, saved_on: date, today: date, zone: tzinfo | None
) -> RecordBlock:
    lang = saved.lang
    month = saved_on.strftime("%Y-%m")
    before, after = (
        monthly_summary(session, visit.asha_id, month, today, saved.rules, zone, exclude_visit_id=excluded)
        for excluded in (visit.id, None)
    )
    lines = [f"{say(lang, 'month')}: {month_name(saved_on, lang)}", say(lang, "compare")]
    lines += [f"{say(lang, name)}: {getattr(before, name)} → {getattr(after, name)}" for name in _COUNTS]
    return _block(saved, "monthly_effect", "\n".join(lines), [], note=say(lang, "note.month"))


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
            _diary_line(saved, home, visit, saved_on, coming),
            _history_entry(saved, home, visit, saved_on),
            _next_visit(session, saved, home, saved_on, coming),
            _monthly_effect(session, saved, visit, saved_on, today, zone),
        ],
    )
