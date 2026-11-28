"""Seed the two demo ASHAs and 8 fictional babies, 4 each.

Run from backend/:  python -m scripts.seed

Safe to run twice. On a database made before logins existed, it gives the mock babies (and
their saved visits) to the demo ASHAs and changes nothing else. The audit log is not touched.
"""

import re
from datetime import date, timedelta

from sqlmodel import Session, select

from app.db import create_db_and_tables, engine
from app.demo import DEMO_ASHAS
from app.models import Asha, Household, Visit
from app.services.auth import hash_pin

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


def seed(session: Session, today: date) -> str:
    ashas = _demo_ashas(session)
    homes = session.exec(select(Household)).all()
    if not homes:
        for number, (age, delivery) in enumerate(_BABIES, start=1):
            asha = _owner(number, ashas)
            session.add(Household(
                mother_name=f"Mock Mother {number}", baby_name=f"Mock Baby {number}",
                village=asha.village_or_ward, delivery_type=delivery,
                birth_date=today - timedelta(days=age), asha_id=asha.id,
            ))
        session.commit()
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
    return f"Demo ASHAs are ready. Gave {adopted} existing mock babies an owner; nothing else changed."


def main() -> None:
    create_db_and_tables()
    with Session(engine) as session:
        print(seed(session, date.today()))


if __name__ == "__main__":
    main()
