"""Seed 8 fictional households with birth dates relative to today.

Run from backend/:  python -m scripts.seed
Does nothing if households already exist, so it is safe to run twice.
"""

from datetime import date, timedelta

from sqlmodel import Session, select

from app.db import create_db_and_tables, engine
from app.models import Household


def _mock_households(today: date) -> list[Household]:
    # Birth dates are offsets from today so that some visits are due today,
    # some are overdue and some are upcoming. Names are fictional.
    return [
        Household(mother_name="Mock Mother 1", baby_name="Mock Baby 1", village="Village A",
                  delivery_type="institutional", birth_date=today - timedelta(days=3)),   # day-3 visit due today
        Household(mother_name="Mock Mother 2", baby_name="Mock Baby 2", village="Village A",
                  delivery_type="home", birth_date=today),                                # day-1 visit due today
        Household(mother_name="Mock Mother 3", baby_name="Mock Baby 3", village="Village B",
                  delivery_type="home", birth_date=today - timedelta(days=10)),           # overdue
        Household(mother_name="Mock Mother 4", baby_name="Mock Baby 4", village="Village B",
                  delivery_type="institutional", birth_date=today - timedelta(days=20)),  # overdue
        Household(mother_name="Mock Mother 5", baby_name="Mock Baby 5", village="Village C",
                  delivery_type="home", birth_date=today - timedelta(days=1)),            # upcoming
        Household(mother_name="Mock Mother 6", baby_name="Mock Baby 6", village="Village C",
                  delivery_type="institutional", birth_date=today - timedelta(days=6)),   # upcoming
        Household(mother_name="Mock Mother 7", baby_name="Mock Baby 7", village="Village D",
                  delivery_type="home", birth_date=today - timedelta(days=40)),           # overdue
        Household(mother_name="Mock Mother 8", baby_name="Mock Baby 8", village="Village D",
                  delivery_type="institutional", birth_date=today - timedelta(days=15)),  # upcoming
    ]


def main() -> None:
    create_db_and_tables()
    with Session(engine) as session:
        existing = session.exec(select(Household)).all()
        if existing:
            print(f"Seed skipped: {len(existing)} household(s) already exist.")
            return
        session.add_all(_mock_households(date.today()))
        session.commit()
        print("Seeded 8 mock households.")


if __name__ == "__main__":
    main()
