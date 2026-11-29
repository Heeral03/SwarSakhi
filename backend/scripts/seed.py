"""Seed the two demo ASHAs and 8 fictional babies, 4 each.

Run from backend/:  python -m scripts.seed

Safe to run twice. On a database made before logins existed, it gives the mock babies (and
their saved visits) to the demo ASHAs and changes nothing else. The audit log is not touched.
"""

import re
from datetime import date, timedelta

from sqlmodel import Session, select

from app.db import create_db_and_tables, engine
from app.demo import DEMO_ASHAS, ENGLISH, MOTHERS, OLD_NAMES
from app.models import Asha, Household, Mother, Visit
from app.services import audit
from app.services.auth import hash_pin
from app.services.mothers import link_mothers

# (days old today, delivery). Offsets from today, so some visits are due, overdue or later.
_BABIES = [
    (3, "institutional"),  # 1: day-3 visit due today
    (0, "home"),  # 2: day-1 visit due today
    (10, "home"),  # 3: overdue
    (20, "institutional"),  # 4: overdue
    (1, "home"),  # 5: due today
    (6, "institutional"),  # 6: later
    (40, "home"),  # 7: overdue
    (15, "institutional"),  # 8: later
]
_MOCK_NAME = re.compile(r"Mock Mother ([1-8])")


def _owner(number: int, ashas: list[Asha]) -> Asha:
    """Odd numbers go to the first ASHA, even to the second: each gets a mix of due dates."""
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


def seed(session: Session, today: date) -> str:
    ashas = _demo_ashas(session)
    homes = session.exec(select(Household)).all()
    if not homes:
        for number, (age, delivery) in enumerate(_BABIES, start=1):
            asha = _owner(number, ashas)
            session.add(Household(
                mother_name=MOTHERS[number - 1], baby_name="",
                village=asha.village_or_ward, delivery_type=delivery,
                birth_date=today - timedelta(days=age), asha_id=asha.id,
            ))
        session.commit()
        link_mothers(session)
        fill_demo_names(session)
        return "Seeded 2 demo ASHAs and 8 mock babies."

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
            f"{renamed} placeholder rows.")


def main() -> None:
    create_db_and_tables()
    with Session(engine) as session:
        print(seed(session, date.today()))


if __name__ == "__main__":
    main()
