"""Plain counts over one ASHA's saved visits and visit schedule. No AI, no judgement.

TODO(verify): real monthly reporting formats have not been checked. These counts are an
example only, not an official report.
"""

from datetime import date, tzinfo

from sqlmodel import Session, select

from app.models import Household, Visit, VisitField
from app.schemas import MonthlySummary, ReportVisit
from app.services.extraction import DANGER_SIGN_FIELD
from app.services.names import Lang, household_names
from app.services.records import local_time, saved_days
from app.services.rules import Rules
from app.services.scheduling import due_visits


def _overdue_now(session: Session, asha_id: int, homes: list[Household], today: date, rules: Rules) -> int:
    done = saved_days(session, asha_id)
    return sum(
        visit.state == "overdue"
        for home in homes
        if not home.hbnc_closed
        for visit in due_visits(home.delivery_type, home.birth_date, done.get(home.id, set()), today, rules)
    )


def _in_month(
    session: Session, asha_id: int, mine: set[int], month: str, zone: tzinfo | None
) -> list[Visit]:
    """Her saved visits of her own babies whose local saved date falls in `month`."""
    query = select(Visit).where(Visit.asha_id == asha_id, Visit.status == "saved")
    return [
        visit for visit in session.exec(query)
        if visit.household_id in mine and local_time(visit.saved_at, zone).strftime("%Y-%m") == month
    ]


def month_visits(
    session: Session, asha_id: int, month: str, zone: tzinfo | None = None, lang: Lang = "hi"
) -> list[ReportVisit]:
    """The visits behind the month's count, newest first, so each can be opened and copied."""
    homes = {h.id: h for h in session.exec(select(Household).where(Household.asha_id == asha_id))}
    visits = _in_month(session, asha_id, set(homes), month, zone)
    return [
        ReportVisit(
            visit_id=v.id, household_id=v.household_id, visit_day=v.visit_day,
            saved_on=local_time(v.saved_at, zone).date(), mother_name=homes[v.household_id].mother_name,
            baby_name=homes[v.household_id].baby_name, twin_order=homes[v.household_id].twin_order,
            **household_names(session, homes[v.household_id], lang),
        )
        for v in sorted(visits, key=lambda v: (v.saved_at, v.id), reverse=True)
    ]


def monthly_summary(
    session: Session, asha_id: int, month: str, today: date, rules: Rules, zone: tzinfo | None = None,
    *, exclude_visit_id: int | None = None,
) -> MonthlySummary:
    """Counts for `month` ("YYYY-MM"), by the local date each visit was saved. `overdue_now`
    is as of `today`, whatever the month. A month with nothing in it gives zeros.

    `exclude_visit_id` leaves one visit out of the month's counts, to show what it added.
    It does not change overdue_now."""
    homes = session.exec(select(Household).where(Household.asha_id == asha_id)).all()
    visits = _in_month(session, asha_id, {home.id for home in homes}, month, zone)
    visits = [visit for visit in visits if visit.id != exclude_visit_id]
    danger, not_taken = set(), set()
    ids = [visit.id for visit in visits]
    for field in session.exec(select(VisitField).where(VisitField.visit_id.in_(ids))):
        if field.field_key == DANGER_SIGN_FIELD and field.polarity == "present":
            danger.add(field.visit_id)
        # Only a required field can be marked "not taken" (confirm refuses others).
        if field.source == "skipped":
            not_taken.add(field.visit_id)
    return MonthlySummary(
        month=month,
        as_of=today,
        visits_done=len(visits),
        overdue_now=_overdue_now(session, asha_id, homes, today, rules),
        babies_visited=len({visit.household_id for visit in visits}),
        danger_sign_present=len(danger),
        with_not_taken=len(not_taken),
    )
