"""Plain counts over one ASHA's saved visits and visit schedule. No AI, no judgement.

TODO(verify): real monthly reporting formats have not been checked. These counts are an
example only, not an official report.
"""

from datetime import date, tzinfo

from sqlmodel import Session, select

from app.models import Household, Visit, VisitField
from app.schemas import MonthlySummary
from app.services.extraction import DANGER_SIGN_FIELD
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


def monthly_summary(
    session: Session, asha_id: int, month: str, today: date, rules: Rules, zone: tzinfo | None = None
) -> MonthlySummary:
    """Counts for `month` ("YYYY-MM"), by the local date each visit was saved. `overdue_now`
    is as of `today`, whatever the month. A month with nothing in it gives zeros."""
    homes = session.exec(select(Household).where(Household.asha_id == asha_id)).all()
    mine = {home.id for home in homes}
    query = select(Visit).where(Visit.asha_id == asha_id, Visit.status == "saved")
    visits = [
        visit for visit in session.exec(query)
        if visit.household_id in mine and local_time(visit.saved_at, zone).strftime("%Y-%m") == month
    ]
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
