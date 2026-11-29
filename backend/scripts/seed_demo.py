"""Mock babies with a few saved mock visits across two months, for each demo ASHA.

Run from backend/, only when you want it:  python -m scripts.seed_demo   (or make seed-demo)

Everything goes the normal way: babies are registered, and each visit passes the confirm
checks and save_visit, which write the audit rows. No model is called: the quotes are
written here and the app checks them against the recap as usual. Visits are marked mock.
Running it twice adds nothing. All data is invented.
"""

from datetime import date, datetime, timedelta, timezone

from sqlmodel import Session, select

from app.db import create_db_and_tables, engine
from app.demo import ENGLISH, HISTORY_MOTHERS, PREGNANT_MOTHERS
from app.models import Asha, Household, Mother, Visit
from app.schemas import BabyEntry, MotherEntry, RegisterBaby, RegisterPregnancy
from app.services import mothers, registration
from app.services.clock import app_today
from app.services.rules import load_rules
from scripts.demo_visits import FULL, NO_TEMPERATURE, SIGN, save_demo_visit

NOTE = "डेमो के लिए नकली डेटा"

_PLAN = (
    (HISTORY_MOTHERS[0], 0, ((3, FULL), (7, SIGN), (14, NO_TEMPERATURE))),
    (HISTORY_MOTHERS[1], 4, ((3, NO_TEMPERATURE), (7, FULL), (14, FULL))),
)


def _first_birth(today: date) -> date:
    """Last month, so early visits fall there and later ones in this month. Never over 42
    days old, and old enough for a visit this month even on the 1st."""
    return min(today.replace(day=1) - timedelta(days=12), today - timedelta(days=14))


def _demo_baby(session: Session, asha: Asha, mother: str, born: date, today: date) -> Household:
    query = select(Household).where(
        Household.asha_id == asha.id, Household.mother_name == mother, Household.family_note == NOTE
    )
    if made := session.exec(query).first():  # from an earlier run, whatever the day
        return made
    # A new profile even if she has a real woman of this name: demo data never joins hers.
    request = RegisterBaby(
        mother_name=mother, mother_name_other=ENGLISH[mother], birth_date=born, delivery_place="institution",
        family_note=NOTE, new_mother=True,
    )
    try:
        return registration.register(session, asha, request, today, datetime.now(timezone.utc))
    except registration.Conflict as there:
        return session.get(Household, there.detail["household_id"])


def _demo_pregnancies(session: Session, asha: Asha, names: tuple[str, ...], today: date) -> int:
    """Invented pregnant women with two ANC notes each. The expected dates are invented too."""
    made = 0
    for number, name in enumerate(names):
        query = select(Mother).where(Mother.asha_id == asha.id, Mother.name == name, Mother.note == NOTE)
        if session.exec(query).first():
            continue
        now = datetime.now(timezone.utc)
        request = RegisterPregnancy(
            name=name, name_other=ENGLISH[name], note=NOTE, edd=today + timedelta(days=45 + 60 * number),
            new_mother=True,
        )
        woman = mothers.register_pregnancy(session, asha, request, today, now)
        for ago, text in ((35, "डेमो: पहली ANC विज़िट लिखी"), (6, "डेमो: कार्ड देखा")):
            entry = MotherEntry(kind="anc", entry_date=today - timedelta(days=ago), note=text)
            mothers.add_mother_entry(session, asha, woman, entry, today, now)
        made += 1
    return made


def _demo_notes(session: Session, asha: Asha, home: Household, today: date) -> None:
    """A weight and a vaccine note for one demo baby, as an ASHA might copy them from a card."""
    for kind, day, value in (("immunisation", 1, "BCG"), ("weight", 3, "2.9"), ("weight", 14, "3.2")):
        on = home.birth_date + timedelta(days=day)
        if on > today:
            continue
        entry = BabyEntry(kind=kind, entry_date=on, value=value, note="डेमो")
        try:
            mothers.add_baby_entry(session, asha, home, entry, today, datetime.now(timezone.utc))
        except registration.Conflict:
            pass  # added by an earlier run


def seed_demo(session: Session, today: date) -> str:
    rules = load_rules()
    ashas = session.exec(select(Asha).where(Asha.is_demo == True).order_by(Asha.id)).all()  # noqa: E712
    if not ashas:
        return "No demo ASHAs. Run `make seed` first. Nothing was added."
    added = pregnant = 0
    for number, asha in enumerate(ashas):
        pregnant += _demo_pregnancies(session, asha, PREGNANT_MOTHERS[number % len(PREGNANT_MOTHERS)], today)
        for mother, later, visits in _PLAN:
            home = _demo_baby(session, asha, mother, _first_birth(today) + timedelta(days=later), today)
            born = home.birth_date
            if later == 0:
                _demo_notes(session, asha, home, today)
            for day, answers in visits:
                due = born + timedelta(days=day + rules["day_offset"])
                saved = select(Visit).where(Visit.household_id == home.id, Visit.visit_day == day)
                if due > today or session.exec(saved).first():
                    continue
                save_demo_visit(session, home, day, answers, due, today, rules)
                added += 1
    return f"Added {added} visits marked mock and {pregnant} pregnant women, for {len(ashas)} demo ASHAs."


def main() -> None:
    create_db_and_tables()
    with Session(engine) as session:
        print(seed_demo(session, app_today()))


if __name__ == "__main__":
    main()
