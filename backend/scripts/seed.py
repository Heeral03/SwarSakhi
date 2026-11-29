"""Seed the two demo ASHAs, each with 6 fictional babies and the saved mock visits their ages
call for. Birth dates are counted back from today, so on the day you seed, each ASHA has
1 late visit, 2 due today, 1 done today and 2 coming this week.

Run from backend/:  python -m scripts.seed

Safe to run twice: babies are only made in an empty database. They get older each day; for
a set dated from today again, start from a new database file (see the README). On a database
made before logins existed, it gives the mock babies (and their saved visits) to the demo
ASHAs. The audit log is only added to.
"""

import re
from datetime import date, timedelta
from typing import NamedTuple

from sqlmodel import Session, select

from app.db import create_db_and_tables, engine
from app.demo import DEMO_ASHAS, ENGLISH, MOTHERS, OLD_NAMES
from app.models import Asha, Household, Mother, Visit
from app.services import audit
from app.services.auth import hash_pin
from app.services.clock import app_today
from app.services.mothers import link_mothers
from app.services.rules import load_rules
from app.services.scheduling import visit_due_date
from scripts.demo_visits import FULL, NO_TEMPERATURE, save_demo_visit


class _Baby(NamedTuple):
    age: int  # days old on the day of seeding
    delivery: str
    saved: tuple[int, ...]  # visit days already saved, each on the day it was due


# The same six for each demo ASHA. A visit whose day is the baby's age is saved today.
_BABIES = (
    _Baby(14, "institutional", (3, 7)),  # day 14 due today
    _Baby(7, "home", (1, 3)),  # day 7 due today
    _Baby(10, "institutional", (3,)),  # day 7 is 3 days late
    _Baby(5, "institutional", (3,)),  # day 7 in 2 days
    _Baby(18, "home", (1, 3, 7, 14)),  # day 21 in 3 days
    _Baby(21, "institutional", (3, 7, 14, 21)),  # day 21 done today
)
_WITHOUT_TEMPERATURE = 7  # one visit day saved as "not taken", so reports have one to show
_MOCK_NAME = re.compile(r"Mock Mother ([1-8])")


def _owner(number: int, ashas: list[Asha]) -> Asha:
    """For rows of earlier versions: odd numbers to the first ASHA, even to the second."""
    return ashas[(number - 1) % len(ashas)]


def _demo_ashas(session: Session) -> list[Asha]:
    found = []
    for demo in DEMO_ASHAS:
        query = select(Asha).where(Asha.name == demo.name, Asha.is_demo == True)  # noqa: E712
        asha = session.exec(query).first()
        if asha is None:
            asha = Asha(name=demo.name, village_or_ward=demo.village_or_ward,
                        pin_hash=hash_pin(demo.pin), is_demo=True)
            session.add(asha)
            session.flush()
        found.append(asha)
    return found


def _rename_placeholders(session: Session) -> int:
    """Give demo rows from earlier versions their invented names. Each change is audited."""
    renamed = 0
    demo = {asha.id for asha in session.exec(select(Asha).where(Asha.is_demo == True))}  # noqa: E712
    for home in session.exec(select(Household)).all():
        if home.mother_name not in OLD_NAMES or home.asha_id not in demo:
            continue
        mother, old_baby = OLD_NAMES[home.mother_name]
        changes = {"mother_name": {"old": home.mother_name, "new": mother}}
        home.mother_name = mother
        profile = session.get(Mother, home.mother_id) if home.mother_id else None
        if profile and profile.name == changes["mother_name"]["old"]:
            profile.name = mother
            session.add(profile)
        if old_baby and home.baby_name == old_baby:  # a name someone typed stays
            changes["baby_name"] = {"old": old_baby, "new": ""}
            home.baby_name = ""
        session.add(home)
        audit.log(session, None, "demo_renamed", {"changes": changes}, asha_id=home.asha_id, household_id=home.id)
        renamed += 1
    session.commit()
    return renamed


def fill_demo_names(session: Session) -> None:
    """Add both spellings to the invented demo people and villages that lack them. Stored names
    are not changed, and nothing outside the demo accounts is touched."""
    ashas = session.exec(select(Asha).where(Asha.is_demo == True)).all()  # noqa: E712
    demo = [asha.id for asha in ashas]
    people = [*ashas, *session.exec(select(Mother).where(Mother.asha_id.in_(demo)))]
    homes = session.exec(select(Household).where(Household.asha_id.in_(demo))).all()
    for record in [*people, *homes]:
        village = record.village_or_ward if isinstance(record, Asha) else record.village
        if village in ENGLISH and not record.village_en:
            record.village_hi, record.village_en = village, ENGLISH[village]
        # A Household's name pair is the baby's name, and demo babies have none.
        if not isinstance(record, Household) and record.name in ENGLISH and not record.name_en:
            record.name_hi, record.name_en = record.name, ENGLISH[record.name]
        session.add(record)
    session.commit()


def _save_earlier_visits(session: Session, made: list, today: date) -> int:
    rules = load_rules()
    count = 0
    for home, plan in made:
        for day in plan.saved:
            answers = NO_TEMPERATURE if plan.age == 10 and day < _WITHOUT_TEMPERATURE else FULL
            due = visit_due_date(home.birth_date, day, rules)
            save_demo_visit(session, home, day, answers, due, today, rules)
            count += 1
    return count


def seed(session: Session, today: date) -> str:
    ashas = _demo_ashas(session)
    homes = session.exec(select(Household)).all()
    if not homes:
        made = []
        for asha, mothers in zip(ashas, MOTHERS):
            for mother, plan in zip(mothers, _BABIES):
                home = Household(
                    mother_name=mother, baby_name="", village=asha.village_or_ward,
                    delivery_type=plan.delivery, birth_date=today - timedelta(days=plan.age), asha_id=asha.id,
                )
                session.add(home)
                made.append((home, plan))
        session.commit()
        link_mothers(session)
        fill_demo_names(session)
        visits = _save_earlier_visits(session, made, today)
        return (f"Seeded 2 demo ASHAs, {len(made)} mock babies and {visits} mock visits, "
                f"dated from {today.isoformat()}.")

    adopted = 0
    for home in homes:
        match = _MOCK_NAME.fullmatch(home.mother_name)
        if home.asha_id is None and match:
            home.asha_id = _owner(int(match[1]), ashas).id
            session.add(home)
            for visit in session.exec(select(Visit).where(Visit.household_id == home.id)):
                visit.asha_id = home.asha_id
                session.add(visit)
            adopted += 1
    session.commit()
    renamed = _rename_placeholders(session)
    link_mothers(session)
    fill_demo_names(session)
    return (f"Demo ASHAs are ready. Gave {adopted} existing mock babies an owner and renamed "
            f"{renamed} placeholder rows. No new babies: this database already has some. For a demo "
            f"set dated from today, see \"Demo data for today\" in the README.")


def main() -> None:
    create_db_and_tables()
    with Session(engine) as session:
        print(seed(session, app_today()))


if __name__ == "__main__":
    main()
