"""Registering a baby, and the few changes allowed afterwards. Plain code, no AI.

Names are stored as typed or dictated, apart from outer spaces. No ID number, phone number,
bank detail, caste or religion is collected. Every change writes an audit row.
"""

import re
import threading
import unicodedata
from datetime import date, datetime, timedelta, timezone
from typing import NamedTuple

from sqlmodel import Session, select

from app.models import Asha, Household, Visit
from app.schemas import BabyDetail, CorrectBaby, EditBaby, RegisterBaby
from app.services import audit, mother_links
from app.services.names import Lang, household_names, script_pair, village_pair
from app.services.names import same_name as _same_name
from app.services.records import local_time
from app.services.rules import Rules, load_rules
from app.services.scheduling import due_visits, visit_days

# TODO(verify) with the programme: the oldest baby that can be registered. Chosen by the team.
MAX_AGE_DAYS = 60
CORRECTION_WINDOW = timedelta(hours=24)
MAX_LENGTHS = {"mother_name": 80, "baby_name": 80, "village": 80, "family_note": 200}
_OTHER_SCRIPT = {"mother_name_other": 80, "baby_name_other": 80}
# 9 digits or more, spaces and punctuation between them allowed: a phone, bank or ID number.
# A date (8 digits) passes. This catches mistakes; it cannot keep every number out.
_LONG_NUMBER = re.compile(r"\d(?:[\s\-.()+/]*\d){8,}")
_PLACE_TO_TYPE = {"home": "home", "institution": "institutional"}
_TYPE_TO_PLACE = {kind: place for place, kind in _PLACE_TO_TYPE.items()}

# One server process: this stops a double tap from making the same baby twice.
_writing = threading.Lock()


class Problem(NamedTuple):
    field: str | None
    problem: str


class Refused(Exception):
    detail: dict


class Invalid(Refused):
    def __init__(self, problems: list[Problem]) -> None:
        super().__init__(problems)
        self.problems = problems


class UnknownMother(Refused):
    """No such profile for this ASHA."""


class Conflict(Refused):
    def __init__(self, problem: str, **more) -> None:
        super().__init__(problem)
        self.detail = {"problem": problem, **more}


def _text_problems(values: dict[str, str]) -> list[Problem]:
    found = []
    for field, value in values.items():
        if len(value) > (MAX_LENGTHS | _OTHER_SCRIPT)[field]:
            found.append(Problem(field, "too_long"))
        if _LONG_NUMBER.search(value):
            found.append(Problem(field, "has_long_number"))
    return found


def _birth_date_problems(birth_date: date, today: date) -> list[Problem]:
    if birth_date > today:
        return [Problem("birth_date", "in_future")]
    if (today - birth_date).days > MAX_AGE_DAYS:
        return [Problem("birth_date", "too_old")]
    return []


def too_old_for_visits(delivery_type: str, birth_date: date, today: date, rules: Rules) -> bool:
    """Older than the last HBNC visit day (42): no visits are made."""
    return (today - birth_date).days > max(visit_days(delivery_type, rules)) + rules["day_offset"]


def _check_duplicate(
    session: Session,
    asha_id: int,
    mother: str,
    born: date,
    *,
    twin_order: int | None = None,
    baby_name: str = "",
    skip: int | None = None,
) -> Household | None:
    """Raises if this mother and birth date are taken. A twin may join exactly one other baby,
    which is returned."""
    same = _same_mother_and_date(session, asha_id, mother, born, skip)
    if not same:
        return None
    if twin_order is None or len(same) > 1:
        raise Conflict("duplicate_baby", household_id=same[0].id)
    sibling = same[0]
    if sibling.twin_order == twin_order:
        raise Invalid([Problem("twin_order", "taken")])
    _check_twin_names(sibling, baby_name)
    return sibling


def _same_mother_and_date(
    session: Session, asha_id: int, mother: str, born: date, skip: int | None
) -> list[Household]:
    query = select(Household).where(Household.asha_id == asha_id, Household.birth_date == born)
    return [
        home for home in session.exec(query.order_by(Household.id))
        if home.id != skip and _same_name(home.mother_name) == _same_name(mother)
    ]


def _check_twin_names(sibling: Household, baby_name: str) -> None:
    if baby_name and sibling.baby_name and _same_name(sibling.baby_name) == _same_name(baby_name):
        raise Invalid([Problem("baby_name", "twin_same_name")])


def _mark_sibling(
    session: Session, asha: Asha, sibling: Household | None, other: Household, now: datetime
) -> None:
    """A first twin added without the tick gets the other number, so both can be told apart."""
    if sibling is None or sibling.twin_order is not None:
        return
    sibling.twin_order = 3 - other.twin_order
    session.add(sibling)
    change = {"twin_order": {"old": None, "new": sibling.twin_order}}
    _audit(session, asha, sibling, "baby_marked_twin", {"changes": change, "because_of": other.id}, now)


def _audit(session: Session, asha: Asha, home: Household, event: str, payload: dict, now: datetime) -> None:
    audit.log(session, None, event, payload | {"mother_id": home.mother_id, "time": now.isoformat()},
              asha_id=asha.id, household_id=home.id)


def _snapshot(home: Household) -> dict:
    return {
        "mother_name": home.mother_name, "baby_name": home.baby_name,
        "baby_sex": home.baby_sex or "not_told", "birth_date": home.birth_date.isoformat(),
        "delivery_place": _TYPE_TO_PLACE[home.delivery_type], "village": home.village,
        "family_note": home.family_note or "", "twin_order": home.twin_order,
    }


def register(
    session: Session, asha: Asha, request: RegisterBaby, today: date, now: datetime, lang: Lang = "hi"
) -> Household:
    text = {key: getattr(request, key).strip() for key in MAX_LENGTHS}
    other = {key: getattr(request, key).strip() for key in _OTHER_SCRIPT}
    mother = None
    if request.mother_id is not None:
        mother = mother_links.hers(session, asha.id, request.mother_id)
        if mother is None:
            raise UnknownMother
        text["mother_name"] = mother.name  # one woman, one spelling
    problems = [] if text["mother_name"] else [Problem("mother_name", "required")]
    if request.twin and request.twin_order is None:
        problems.append(Problem("twin_order", "required"))
    elif not request.twin and request.twin_order is not None:
        problems.append(Problem("twin_order", "not_a_twin"))
    problems += _text_problems(text) + _text_problems(other) + _birth_date_problems(request.birth_date, today)
    if problems:
        raise Invalid(problems)
    delivery_type = _PLACE_TO_TYPE[request.delivery_place]
    with _writing:
        sibling = _check_duplicate(
            session, asha.id, text["mother_name"], request.birth_date,
            twin_order=request.twin_order, baby_name=text["baby_name"],
        )
        if mother is None and sibling is not None and sibling.mother_id is not None:
            mother = mother_links.hers(session, asha.id, sibling.mother_id)  # twins share her
        if mother is None:
            # Two women can share a name, so she is asked; the records are never merged by guess.
            if not request.new_mother and (known := mother_links.same_named(session, asha.id, text["mother_name"])):
                raise Conflict("mother_exists", mothers=[mother_links.brief(session, m, lang) for m in known])
            village = text["village"] or asha.village_or_ward
            mother = mother_links.create(
                session, asha.id, text["mother_name"], village,
                names=script_pair(text["mother_name"], other["mother_name_other"]),
                villages=village_pair(asha, village),
            )
        if sibling is not None and sibling.mother_id is None:
            sibling.mother_id = mother.id
            session.add(sibling)
        village = text["village"] or asha.village_or_ward
        baby_pair = script_pair(text["baby_name"], other["baby_name_other"])
        village_hi, village_en = village_pair(asha, village)
        home = Household(
            **(text | {"village": village, "mother_name": mother.name}),
            name_hi=baby_pair[0], name_en=baby_pair[1], village_hi=village_hi, village_en=village_en,
            mother_id=mother.id,
            baby_sex=request.baby_sex, birth_date=request.birth_date, delivery_type=delivery_type,
            asha_id=asha.id, created_at=now, twin_order=request.twin_order,
            hbnc_closed=too_old_for_visits(delivery_type, request.birth_date, today, load_rules()),
        )
        session.add(home)
        session.flush()
        _audit(session, asha, home, "baby_registered", {"baby": _snapshot(home)}, now)
        _mark_sibling(session, asha, sibling, home, now)
        # Her newborn ends the pregnancy she was registered with. An older baby does not.
        pregnancy = mother_links.active_pregnancy(session, mother.id)
        if pregnancy is not None and request.birth_date >= pregnancy.registered_on:
            mother_links.deliver(session, pregnancy, request.birth_date, request.delivery_place, now, home.id)
        session.commit()
    session.refresh(home)
    return home


def edit(session: Session, asha: Asha, home: Household, request: EditBaby, now: datetime) -> None:
    text = {key: value.strip() for key, value in request.model_dump(exclude_none=True).items()}
    problems = [Problem("village", "required")] if text.get("village") == "" else []
    if problems := problems + _text_problems(text):
        raise Invalid(problems)
    changes = {
        key: {"old": getattr(home, key) or "", "new": value}
        for key, value in text.items()
        if (getattr(home, key) or "") != value
    }
    if not changes:
        return
    if home.twin_order and "baby_name" in changes:
        for sibling in _same_mother_and_date(session, asha.id, home.mother_name, home.birth_date, home.id):
            _check_twin_names(sibling, changes["baby_name"]["new"])
    for key, change in changes.items():
        setattr(home, key, change["new"])
    # A changed name or village no longer matches the old spellings.
    if "baby_name" in changes:
        home.name_hi = home.name_en = None
    if "village" in changes:
        home.village_hi, home.village_en = village_pair(asha, home.village)
    session.add(home)
    _audit(session, asha, home, "baby_edited", {"changes": changes}, now)
    session.commit()
    session.refresh(home)


def _utc(moment: datetime) -> datetime:
    # SQLite gives times back without a zone. They are always stored in UTC.
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def _why_not_correctable(session: Session, home: Household, now: datetime) -> str | None:
    if home.corrected_at is not None:
        return "already_corrected"
    if home.created_at is None or now - _utc(home.created_at) > CORRECTION_WINDOW:
        return "correction_window_closed"
    # A saved visit was recorded against these dates, so they stay.
    saved = select(Visit).where(Visit.household_id == home.id, Visit.status == "saved")
    return "visit_already_saved" if session.exec(saved).first() else None


def correct(
    session: Session, asha: Asha, home: Household, request: CorrectBaby, today: date, now: datetime
) -> None:
    with _writing:
        session.refresh(home)
        if reason := _why_not_correctable(session, home, now):
            raise Conflict(reason)
        born = request.birth_date or home.birth_date
        place = request.delivery_place or _TYPE_TO_PLACE[home.delivery_type]
        before = _snapshot(home)
        changes = {
            key: {"old": before[key], "new": new}
            for key, new in (("birth_date", born.isoformat()), ("delivery_place", place))
            if before[key] != new
        }
        if not changes:
            raise Invalid([Problem(None, "nothing_to_correct")])
        if born != home.birth_date:
            if problems := _birth_date_problems(born, today):
                raise Invalid(problems)
            sibling = _check_duplicate(
                session, asha.id, home.mother_name, born,
                twin_order=home.twin_order, baby_name=home.baby_name, skip=home.id,
            )
            _mark_sibling(session, asha, sibling, home, now)
        home.birth_date, home.delivery_type = born, _PLACE_TO_TYPE[place]
        home.corrected_at = now
        home.hbnc_closed = too_old_for_visits(home.delivery_type, born, today, load_rules())
        session.add(home)
        _audit(session, asha, home, "baby_corrected", {"changes": changes}, now)
        session.commit()
    session.refresh(home)


def detail(
    session: Session, home: Household, today: date, now: datetime, rules: Rules, lang: Lang = "hi"
) -> BabyDetail:
    """One baby with its whole visit schedule, worked out by scheduling.py."""
    saved = select(Visit).where(Visit.household_id == home.id, Visit.status == "saved")
    done = {visit.visit_day: visit.saved_at for visit in session.exec(saved)}
    visits = [] if home.hbnc_closed else due_visits(home.delivery_type, home.birth_date, done, today, rules)
    for planned in visits:
        if planned.state == "done" and done[planned.visit_day]:
            planned.done_on = local_time(done[planned.visit_day]).date()
        elif planned.state == "overdue":
            planned.days_late = (today - planned.due_date).days
    return BabyDetail(
        **_snapshot(home), **household_names(session, home, lang), mother_id=home.mother_id, id=home.id,
        age_days=(today - home.birth_date).days,
        hbnc_closed=bool(home.hbnc_closed), visits=visits,
        can_correct=_why_not_correctable(session, home, now) is None,
    )
