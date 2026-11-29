"""Mock babies with a few saved mock visits across two months, for each demo ASHA.

Run from backend/, only when you want it:  python -m scripts.seed_demo   (or make seed-demo)

Everything goes the normal way: babies are registered, and each visit passes the confirm
checks and save_visit, which write the audit rows. No model is called: the quotes are
written here and the app checks them against the recap as usual. Visits are marked mock.
Running it twice adds nothing. All data is invented.
"""

from datetime import date, datetime, time, timedelta, timezone

from sqlmodel import Session, select

from app.db import create_db_and_tables, engine
from app.demo import ENGLISH, HISTORY_MOTHERS, PREGNANT_MOTHERS
from app.models import Asha, Household, Mother, Visit
from app.routers.form import form_fields
from app.schemas import (
    AiOriginal,
    BabyEntry,
    ConfirmField,
    ConfirmRequest,
    ExtractedField,
    FormField,
    MotherEntry,
    RegisterBaby,
    RegisterPregnancy,
)
from app.services import mothers, registration
from app.services.confirm import check_confirmation
from app.services.extraction import check_answers
from app.services.rules import Rules, load_rules
from app.services.visits import save_visit

NOTE = "डेमो के लिए नकली डेटा"

_QUOTES = {
    "cord": ("नाल सूखी है", None),
    "baby_weight": ("बच्चे का वज़न 2.9 किलो है", None),
    "baby_temperature": ("बच्चे का तापमान 98.4 है", None),
    "mother_bleeding": ("माँ को ज़्यादा ब्लीडिंग नहीं है", "absent"),
}
_FEEDS_WELL = {"feeding": ("बच्चा दूध अच्छे से पी रहा है", None)}
_NO_SIGN = {"baby_danger_signs": ("कोई खतरे का निशान नहीं है", "absent")}


def _recap(answers: dict) -> str:
    return "".join(f"{quote}। " for quote, _ in answers.values() if quote).strip()


# Three kinds of invented visit: complete, one with a danger sign, one with no temperature.
_FULL = _FEEDS_WELL | _QUOTES | _NO_SIGN
_SIGN = {
    "feeding": ("बच्चा दूध नहीं पी रहा है", None),
    "baby_danger_signs": ("बच्चा दूध नहीं पी रहा है", "present"),
} | _QUOTES
_NO_TEMPERATURE = {k: v for k, v in _FULL.items() if k != "baby_temperature"}
_PLAN = (
    (HISTORY_MOTHERS[0], 0, ((3, _FULL), (7, _SIGN), (14, _NO_TEMPERATURE))),
    (HISTORY_MOTHERS[1], 4, ((3, _NO_TEMPERATURE), (7, _FULL), (14, _FULL))),
)


def _first_birth(today: date) -> date:
    """Last month, so early visits fall there and later ones in this month. Never over 42
    days old, and old enough for a visit this month even on the 1st."""
    return min(today.replace(day=1) - timedelta(days=12), today - timedelta(days=14))


def _resolved(recap: str, day: int, answers: dict, rules: Rules) -> ConfirmRequest:
    """The request the Review screen would send, with each flag dealt with as she might."""
    full = {f.id: {"quote": None, "polarity": None} for f in form_fields(rules, day)}
    for key, (quote, polarity) in answers.items():
        full[key] = {"quote": quote, "polarity": polarity}
    result = check_answers(recap, day, full, rules)
    forms: dict[str, FormField] = {f.id: f for f in form_fields(rules, day)}
    flagged = {gap.field_key for gap in result.gaps}

    def sent(found: ExtractedField) -> ConfirmField:
        form = forms[found.id]
        number = found.value if form.kind == "number" else None
        value, polarity, source = found.value, found.polarity, "ai_verified"
        if found.id in flagged or found.status == "cleared":
            if value is None and polarity is None and form.required:
                source = "skipped"
            elif form.yes_no and polarity:
                source = "typed_edit"  # a tap on the answer
            else:
                source = "accepted_flagged"
        return ConfirmField(
            id=found.id, value=value, number=number, polarity=polarity, source=source,
            ai=AiOriginal(**found.model_dump(include=set(AiOriginal.model_fields))),
        )

    fields = [sent(found) for found in result.fields]
    return ConfirmRequest(
        household_id=0, visit_day=day, recap_text=recap, fields=fields,
        skipped=[f.id for f in fields if f.source == "skipped"], ai_source="mock",
    )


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


def _visit_time(day: date) -> datetime:
    """Noon on that day, local time. For today, not later than the present moment."""
    noon = datetime.combine(day, time(12)).astimezone()
    now = datetime.now().astimezone()
    return min(noon, now) if day == now.date() else noon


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
                request = _resolved(_recap(answers), day, answers, rules)
                request.household_id = home.id
                rebuilt, problems = check_confirmation(request, rules)
                if problems:  # the rules changed: fix the invented recaps, never skip the checks
                    raise RuntimeError(f"demo visit refused by the confirm checks: {problems}")
                save_visit(session, home, request, rebuilt, today, rules, visited_at=_visit_time(due))
                added += 1
    return f"Added {added} visits marked mock and {pregnant} pregnant women, for {len(ashas)} demo ASHAs."


def main() -> None:
    create_db_and_tables()
    with Session(engine) as session:
        print(seed_demo(session, date.today()))


if __name__ == "__main__":
    main()
