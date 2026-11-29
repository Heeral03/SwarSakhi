"""Mothers' profiles: pregnancies, delivery, and dated entries. Record only.

Nothing here works out a date, a schedule, a due or late state, or any judgement. No ANC,
PNC, HBYC or immunisation schedule has been checked, so none is applied.
"""

import re
import unicodedata
from datetime import date, datetime, timedelta

from sqlmodel import Session, select

from app.models import Asha, CareEntry, Household, Mother, Pregnancy, Visit
from app.schemas import (
    BabyEntry,
    CareEntryOut,
    MotherDetail,
    MotherEntry,
    MotherEntryOut,
    MotherRow,
    MotherVisit,
    PregnancyOut,
    RecordDelivery,
    RegisterPregnancy,
)
from app.services import audit, mother_links, records, registration
from app.services.names import Lang, household_names, mother_village, person, same_name, script_pair, village_pair
from app.services.registration import Conflict, Invalid, Problem, UnknownMother
from app.services.rules import Rules

# TODO(verify) chosen by the team to catch typing mistakes. They are not medical limits.
EDD_BEFORE_TODAY = timedelta(days=60)
EDD_AFTER_TODAY = timedelta(days=300)
OLDEST_MOTHER_ENTRY = timedelta(days=300)
MAX_WEIGHT_KG = 100
_NAME, _VILLAGE, _PREGNANCY_NOTE, _ENTRY_NOTE, _VACCINE = 80, 80, 200, 500, 80
_LONG_NUMBER = registration._LONG_NUMBER


def _text_problems(field: str, value: str, limit: int) -> list[Problem]:
    found = [Problem(field, "too_long")] if len(value) > limit else []
    return found + ([Problem(field, "has_long_number")] if _LONG_NUMBER.search(value) else [])


def _audit(session, asha_id, mother_id, household_id, event, payload, now) -> None:
    audit.log(session, None, event, payload | {"mother_id": mother_id, "time": now.isoformat()},
              asha_id=asha_id, household_id=household_id)


def owned(session: Session, asha: Asha, mother_id: int) -> Mother:
    if mother := mother_links.hers(session, asha.id, mother_id):
        return mother
    raise UnknownMother


# --- writing ---


def register_pregnancy(
    session: Session, asha: Asha, request: RegisterPregnancy, today: date, now: datetime, lang: Lang = "hi"
) -> Mother:
    mother = owned(session, asha, request.mother_id) if request.mother_id is not None else None
    name, village, note = request.name.strip(), request.village.strip(), request.note.strip()
    other = request.name_other.strip()
    problems = [] if mother or name else [Problem("name", "required")]
    problems += _text_problems("name", name, _NAME) + _text_problems("village", village, _VILLAGE)
    problems += _text_problems("note", note, _PREGNANCY_NOTE) + _text_problems("name_other", other, _NAME)
    if request.edd and not today - EDD_BEFORE_TODAY <= request.edd <= today + EDD_AFTER_TODAY:
        problems.append(Problem("edd", "out_of_range"))
    if problems:
        raise Invalid(problems)
    with registration._writing:
        if mother is None:
            if not request.new_mother and (known := mother_links.same_named(session, asha.id, name)):
                raise Conflict("mother_exists", mothers=[mother_links.brief(session, m, lang) for m in known])
            village = village or asha.village_or_ward
            mother = mother_links.create(
                session, asha.id, name, village,
                names=script_pair(name, other), villages=village_pair(asha, village),
            )
            mother.note = note
        elif mother_links.active_pregnancy(session, mother.id):
            raise Conflict("already_pregnant", mother_id=mother.id)
        pregnancy = Pregnancy(asha_id=asha.id, mother_id=mother.id, registered_on=today, edd=request.edd)
        session.add_all([mother, pregnancy])
        session.flush()
        _audit(session, asha.id, mother.id, None, "pregnancy_registered", {
            "pregnancy_id": pregnancy.id, "name": mother.name, "village": mother.village, "note": note,
            "edd": request.edd.isoformat() if request.edd else None,
        }, now)
        session.commit()
    session.refresh(mother)
    return mother


def record_delivery(
    session: Session, mother: Mother, request: RecordDelivery, today: date, now: datetime
) -> None:
    if request.delivery_date > today:
        raise Invalid([Problem("delivery_date", "in_future")])
    if request.delivery_date < today - OLDEST_MOTHER_ENTRY:
        raise Invalid([Problem("delivery_date", "too_old")])
    with registration._writing:
        pregnancy = mother_links.active_pregnancy(session, mother.id)
        if pregnancy is None:
            raise Conflict("no_active_pregnancy")
        mother_links.deliver(session, pregnancy, request.delivery_date, request.delivery_place, now)
        session.commit()


def _weight(typed: str) -> str | None:
    """The number as typed, Devanagari digits written as 0-9. None if it is not a weight."""
    text = "".join(str(unicodedata.digit(c)) if c.isdecimal() else c for c in typed)
    ok = re.fullmatch(r"[0-9]{1,3}(\.[0-9]{1,2})?", text) and 0 < float(text) <= MAX_WEIGHT_KG
    return text if ok else None


def _entry_value(kind: str, typed: str) -> tuple[str | None, list[Problem]]:
    if kind not in ("weight", "immunisation"):
        return None, [Problem("value", "not_used")] if typed else []
    if not typed:
        return None, [Problem("value", "required")]
    if kind == "immunisation":
        return typed, _text_problems("value", typed, _VACCINE)
    weight = _weight(typed)
    return weight, [] if weight else [Problem("value", "not_a_number")]


def _add_entry(
    session: Session, asha: Asha, request: MotherEntry | BabyEntry, problems: list[Problem],
    now: datetime, *, mother_id: int | None, household_id: int | None, pregnancy_id: int | None = None,
) -> CareEntryOut:
    """Check and save one entry. The caller holds the write lock."""
    note = request.note.strip()
    value, value_problems = _entry_value(request.kind, request.value.strip())
    if problems := problems + value_problems + _text_problems("note", note, _ENTRY_NOTE):
        raise Invalid(problems)
    target = CareEntry.household_id == household_id if household_id else CareEntry.mother_id == mother_id
    twin = select(CareEntry).where(
        CareEntry.asha_id == asha.id, target, CareEntry.kind == request.kind,
        CareEntry.entry_date == request.entry_date, CareEntry.value == value, CareEntry.note == note,
    )
    if session.exec(twin).first():
        raise Conflict("same_entry")  # a double tap, or a retry after a lost reply
    entry = CareEntry(
        asha_id=asha.id, mother_id=mother_id, household_id=household_id, kind=request.kind,
        entry_date=request.entry_date, value=value, note=note, pregnancy_id=pregnancy_id,
    )
    session.add(entry)
    session.flush()
    out = _entry_out(entry)
    _audit(session, asha.id, mother_id, household_id, "care_entry_added",
           {"entry": out.model_dump(mode="json")}, now)
    session.commit()
    return out


def add_mother_entry(
    session: Session, asha: Asha, mother: Mother, request: MotherEntry, today: date, now: datetime
) -> CareEntryOut:
    problems = []
    if request.entry_date > today:
        problems.append(Problem("entry_date", "in_future"))
    elif request.entry_date < today - OLDEST_MOTHER_ENTRY:
        problems.append(Problem("entry_date", "too_old"))
    with registration._writing:
        if request.kind == "anc":
            pregnancy = mother_links.active_pregnancy(session, mother.id)
            if pregnancy is None:
                raise Conflict("no_active_pregnancy")
        else:
            if not _has_delivered(session, mother.id):
                raise Conflict("not_delivered")
            pregnancy = _last_delivered(session, mother.id)
        return _add_entry(session, asha, request, problems, now, mother_id=mother.id, household_id=None,
                          pregnancy_id=pregnancy.id if pregnancy else None)


def add_baby_entry(
    session: Session, asha: Asha, home: Household, request: BabyEntry, today: date, now: datetime
) -> CareEntryOut:
    problems = []
    if request.entry_date > today:
        problems.append(Problem("entry_date", "in_future"))
    elif request.entry_date < home.birth_date:
        problems.append(Problem("entry_date", "before_birth"))
    with registration._writing:
        return _add_entry(session, asha, request, problems, now, mother_id=home.mother_id, household_id=home.id)


# --- reading ---


def _has_delivered(session: Session, mother_id: int) -> bool:
    delivered = select(Pregnancy).where(Pregnancy.mother_id == mother_id, Pregnancy.delivery_date != None)  # noqa: E711
    baby = select(Household).where(Household.mother_id == mother_id)
    return bool(session.exec(delivered).first() or session.exec(baby).first())


def _last_delivered(session: Session, mother_id: int) -> Pregnancy | None:
    query = select(Pregnancy).where(Pregnancy.mother_id == mother_id, Pregnancy.delivery_date != None)  # noqa: E711
    return max(session.exec(query), key=lambda p: (p.delivery_date, p.id), default=None)


def _entry_out(entry: CareEntry) -> CareEntryOut:
    return CareEntryOut(id=entry.id, kind=entry.kind, entry_date=entry.entry_date,
                        value=entry.value, note=entry.note)


def _entries(session: Session, *where) -> list[CareEntryOut]:
    found = session.exec(select(CareEntry).where(*where)).all()
    return [_entry_out(e) for e in sorted(found, key=lambda e: (e.entry_date, e.id), reverse=True)]


def _mother_entries(session: Session, mother: Mother) -> list[MotherEntryOut]:
    query = select(CareEntry).where(
        CareEntry.mother_id == mother.id, CareEntry.household_id == None,  # noqa: E711
        CareEntry.asha_id == mother.asha_id,
    )
    found = sorted(session.exec(query), key=lambda e: (e.entry_date, e.id), reverse=True)
    return [MotherEntryOut(**_entry_out(e).model_dump(), pregnancy_id=e.pregnancy_id) for e in found]


def baby_entries(session: Session, home: Household) -> list[CareEntryOut]:
    """Call only after checking the baby is hers."""
    return _entries(session, CareEntry.household_id == home.id, CareEntry.asha_id == home.asha_id)


def mother_rows(session: Session, asha_id: int, lang: Lang = "hi") -> list[MotherRow]:
    """All her mothers: pregnant ones first (nearest entered date first), then by name."""
    babies: dict[int, int] = {}
    for home in session.exec(select(Household).where(Household.asha_id == asha_id)):
        if home.mother_id:
            babies[home.mother_id] = babies.get(home.mother_id, 0) + 1
    current = {
        p.mother_id: p
        for p in session.exec(select(Pregnancy).where(Pregnancy.asha_id == asha_id))
        if p.delivery_date is None
    }
    rows = [
        MotherRow(
            id=m.id, name=m.name, village=m.village, status="pregnant" if m.id in current else "mother",
            display_name=person(m, lang), display_village=mother_village(m, lang),
            edd=current[m.id].edd if m.id in current else None, baby_count=babies.get(m.id, 0),
        )
        for m in session.exec(select(Mother).where(Mother.asha_id == asha_id))
    ]
    return sorted(rows, key=lambda r: (r.status != "pregnant", r.edd or date.max, r.name, r.id))


def detail(session: Session, mother: Mother, today: date, rules: Rules, lang: Lang = "hi") -> MotherDetail:
    """One woman's whole record. Call only after checking she is on this ASHA's list."""
    pregnancies = sorted(
        session.exec(select(Pregnancy).where(Pregnancy.mother_id == mother.id)),
        key=lambda p: p.id, reverse=True,
    )
    babies = [r for r in records.record_rows(session, mother.asha_id, today, rules, lang) if r.mother_id == mother.id]
    names = {baby.id: baby for baby in babies}
    query = select(Visit).where(Visit.asha_id == mother.asha_id, Visit.status == "saved")
    visits = sorted(
        (v for v in session.exec(query) if v.household_id in names),
        key=lambda v: (v.saved_at, v.id), reverse=True,
    )
    return MotherDetail(
        id=mother.id, name=mother.name, village=mother.village, note=mother.note,
        display_name=person(mother, lang), display_village=mother_village(mother, lang),
        status="pregnant" if any(p.delivery_date is None for p in pregnancies) else "mother",
        pregnancies=[PregnancyOut(**p.model_dump(exclude={"asha_id", "mother_id"})) for p in pregnancies],
        babies=sorted(babies, key=lambda b: (b.birth_date, b.twin_order or 0, b.id), reverse=False),
        entries=_mother_entries(session, mother),
        visits=[
            MotherVisit(
                visit_id=v.id, household_id=v.household_id, visit_day=v.visit_day,
                saved_on=records.local_time(v.saved_at).date(),
                baby_name=names[v.household_id].baby_name, twin_order=names[v.household_id].twin_order,
                **household_names(session, session.get(Household, v.household_id), lang),
            )
            for v in visits
        ],
    )


# --- babies saved before mothers had profiles ---


def link_mothers(session: Session) -> int:
    """Give each unlinked baby a mother's profile. Safe to run again. Returns profiles made.

    Only babies with the same mother name AND birth date (twins) share one. Other babies
    with the same name get separate profiles: they may be two different women.
    """
    query = select(Household).where(Household.mother_id == None, Household.asha_id != None)  # noqa: E711
    made: dict[tuple, Mother] = {}
    created = 0
    for home in session.exec(query.order_by(Household.id)).all():
        key = (home.asha_id, same_name(home.mother_name), home.birth_date)
        if key not in made:
            made[key] = mother_links.create(
                session, home.asha_id, home.mother_name, home.village,
                villages=(home.village_hi, home.village_en),
            )
            created += 1
        home.mother_id = made[key].id
        session.add(home)
        audit.log(session, None, "mother_linked", {"mother_id": made[key].id},
                  asha_id=home.asha_id, household_id=home.id)
    session.commit()
    return created
