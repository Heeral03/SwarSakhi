"""Everything saved for one ASHA's babies. Plain reads, no AI."""

from datetime import date, datetime, timezone, tzinfo

from sqlmodel import Session, select

from app.models import Household, Visit, VisitField
from app.schemas import RecordRow, SavedVisitRow
from app.services.clock import app_zone
from app.services.names import Lang, household_names
from app.services.rules import Rules
from app.services.scheduling import next_visit, visit_days

_ORDER = {"pending": 0, "over_42": 1, "all_done": 2}


def saved_days(session: Session, asha_id: int) -> dict[int, set[int]]:
    """The visit days she has saved, by baby."""
    found: dict[int, set[int]] = {}
    for visit in session.exec(select(Visit).where(Visit.status == "saved", Visit.asha_id == asha_id)):
        found.setdefault(visit.household_id, set()).add(visit.visit_day)
    return found


def last_saved(session: Session, home: Household) -> Visit | None:
    """Her saved visit of this baby with the highest visit day."""
    query = select(Visit).where(
        Visit.household_id == home.id, Visit.asha_id == home.asha_id, Visit.status == "saved"
    ).order_by(Visit.visit_day.desc())
    return session.exec(query).first()


def record_rows(
    session: Session, asha_id: int, today: date, rules: Rules, lang: Lang = "hi"
) -> list[RecordRow]:
    """All her babies. "all_done": every visit saved. "over_42": past the last visit day with
    visits not saved, or registered too old for any. "pending": visits still to come or late."""
    done = saved_days(session, asha_id)
    rows = []
    for home in session.exec(select(Household).where(Household.asha_id == asha_id)):
        age = (today - home.birth_date).days
        coming = None
        if home.hbnc_closed:
            status = "over_42"
        else:
            coming = next_visit(home.delivery_type, home.birth_date, done.get(home.id, set()), today, rules)
            last_day = max(visit_days(home.delivery_type, rules)) + rules["day_offset"]
            status = "all_done" if coming is None else "over_42" if age > last_day else "pending"
        last = last_saved(session, home)
        rows.append(RecordRow(
            last_visit_day=last.visit_day if last else None,
            last_visit_on=local_time(last.saved_at).date() if last and last.saved_at else None,
            id=home.id, mother_name=home.mother_name, baby_name=home.baby_name,
            twin_order=home.twin_order, mother_id=home.mother_id, baby_sex=home.baby_sex,
            **household_names(session, home, lang),
            birth_date=home.birth_date, age_days=age, status=status,
            next_visit_day=coming.visit_day if coming else None,
            next_visit_due=coming.due_date if coming else None,
        ))
    return sorted(rows, key=lambda r: (_ORDER[r.status], r.next_visit_due or date.max, r.age_days, r.id))


def local_time(stored: datetime, zone: tzinfo | None = None) -> datetime:
    """A stored time (UTC, which SQLite returns without a zone) in the app's time zone.

    A visit saved just after midnight in India belongs to that day, not the UTC day before.
    """
    aware = stored if stored.tzinfo else stored.replace(tzinfo=timezone.utc)
    return aware.astimezone(zone or app_zone())


def saved_visits(session: Session, home: Household) -> list[SavedVisitRow]:
    """One baby's saved visits, newest first. Call only after checking the baby is hers."""
    query = select(Visit).where(
        Visit.household_id == home.id, Visit.asha_id == home.asha_id, Visit.status == "saved"
    )
    rows = []
    for visit in sorted(session.exec(query), key=lambda v: (v.saved_at, v.id), reverse=True):
        fields = session.exec(select(VisitField).where(VisitField.visit_id == visit.id)).all()
        kept = all(field.needed_review is not None for field in fields)
        rows.append(SavedVisitRow(
            visit_id=visit.id, visit_day=visit.visit_day, saved_on=local_time(visit.saved_at).date(),
            reviews_resolved=sum(field.needed_review for field in fields) if kept else None,
        ))
    return rows
