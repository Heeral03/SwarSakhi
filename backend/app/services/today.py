"""The Today page: which of her houses is late, due, done today or coming. Plain reads.

Each baby appears once at most. Work still waiting comes first: a baby with a late or due
visit stays there even if another of its visits was saved today. Dates are in the app's
time zone. TODO(verify): a missed visit stays "late" until it is saved, even after day 42.
"""

from datetime import date, timedelta

from sqlmodel import Session, select

from app.models import Household, Visit
from app.schemas import TodayCard, TodayView
from app.services.names import Lang, household_names
from app.services.records import local_time
from app.services.rules import Rules
from app.services.scheduling import next_visit, visit_due_date

COMING_DAYS = 7


def today_view(session: Session, asha_id: int, today: date, rules: Rules, lang: Lang = "hi") -> TodayView:
    saved: dict[int, list[Visit]] = {}
    for visit in session.exec(select(Visit).where(Visit.asha_id == asha_id, Visit.status == "saved")):
        saved.setdefault(visit.household_id, []).append(visit)

    found: dict[str, list[TodayCard]] = {"overdue": [], "due_today": [], "done_today": [], "coming": []}
    for home in session.exec(select(Household).where(Household.asha_id == asha_id).order_by(Household.id)):
        mine = saved.get(home.id, [])
        coming = None
        if not home.hbnc_closed:
            done = {visit.visit_day for visit in mine}
            coming = next_visit(home.delivery_type, home.birth_date, done, today, rules)
        today_visits = [v for v in mine if v.saved_at and local_time(v.saved_at).date() == today]

        def card(day: int, due: date, **more) -> TodayCard:
            return TodayCard(
                household_id=home.id, mother_name=home.mother_name, baby_name=home.baby_name,
                twin_order=home.twin_order, baby_sex=home.baby_sex, village=home.village,
                age_days=(today - home.birth_date).days, visit_day=day, due_date=due,
                **household_names(session, home, lang), **more,
            )

        if coming and coming.state == "overdue":
            late = (today - coming.due_date).days
            found["overdue"].append(card(coming.visit_day, coming.due_date, days_late=late))
        elif coming and coming.state == "due_today":
            found["due_today"].append(card(coming.visit_day, coming.due_date))
        elif today_visits:
            latest = max(today_visits, key=lambda v: (v.saved_at, v.id))
            due = visit_due_date(home.birth_date, latest.visit_day, rules)
            found["done_today"].append(card(latest.visit_day, due, visit_id=latest.id))
        elif coming and coming.due_date <= today + timedelta(days=COMING_DAYS):
            found["coming"].append(card(coming.visit_day, coming.due_date))

    for name in ("overdue", "coming"):
        found[name].sort(key=lambda c: (c.due_date, c.household_id))
    return TodayView(date=today, **found)
