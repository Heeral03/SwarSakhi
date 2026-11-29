"""Household routes. Due dates come from scheduling.py: plain code, never the LLM."""

import logging
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlmodel import Session, select

from app.db import get_session
from app.models import Asha, Household, utcnow
from app.routers.deps import current_asha, owned_household
from app.schemas import (
    BabyDetail,
    BabyEntry,
    CareEntryOut,
    CorrectBaby,
    DueState,
    EditBaby,
    HouseholdSummary,
    RecordRow,
    RegisterBaby,
    SavedVisitRow,
)
from app.services import mothers, records, registration
from app.services.clock import app_today
from app.services.annexure import FormFormatError
from app.services.form_pdf import PdfUnavailable, build_form, render_pdf, to_html
from app.services.names import Lang, household_names
from app.services.rules import load_rules
from app.services.scheduling import next_visit

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/households", tags=["households"], dependencies=[Depends(current_asha)])

_DUE_STATE: dict[str, DueState] = {"overdue": "overdue", "due_today": "due", "upcoming": "later"}
_ORDER: dict[DueState, int] = {"overdue": 0, "due": 1, "later": 2}


def get_today() -> date:
    """Dependency, so tests can fix the date."""
    return app_today()


def get_now() -> datetime:
    """Dependency, for the 24-hour correction window."""
    return utcnow()


def _refused(error: registration.Refused) -> HTTPException:
    if isinstance(error, registration.UnknownMother):
        return HTTPException(status_code=404, detail="Unknown mother.")
    if isinstance(error, registration.Invalid):
        return HTTPException(status_code=422, detail=[p._asdict() for p in error.problems])
    return HTTPException(status_code=409, detail=error.detail)


@router.get("", response_model=list[HouseholdSummary])
def list_households(
    lang: Lang = "hi",
    session: Session = Depends(get_session),
    today: date = Depends(get_today),
    asha: Asha = Depends(current_asha),
) -> list[HouseholdSummary]:
    """Her babies, each with the next visit not yet saved. Overdue first, then due, then later."""
    done = records.saved_days(session, asha.id)

    summaries = []
    for home in session.exec(select(Household).where(Household.asha_id == asha.id)):
        if home.hbnc_closed:  # registered too old for any visit
            continue
        visit = next_visit(home.delivery_type, home.birth_date, done.get(home.id, set()), today)
        if visit is None:  # every scheduled visit is saved
            continue
        summaries.append(
            HouseholdSummary(
                **home.model_dump(exclude={"birth_date"}),
                **household_names(session, home, lang),
                age_days=(today - home.birth_date).days,
                next_visit_day=visit.visit_day,
                next_visit_due=visit.due_date,
                due_state=_DUE_STATE[visit.state],
            )
        )
    return sorted(summaries, key=lambda s: (_ORDER[s.due_state], s.next_visit_due, s.id))


# Before "/{household_id}", or "records" would be read as an id.
@router.get("/records", response_model=list[RecordRow])
def list_records(
    lang: Lang = "hi",
    session: Session = Depends(get_session),
    today: date = Depends(get_today),
    asha: Asha = Depends(current_asha),
) -> list[RecordRow]:
    """Every one of her babies, including those with nothing left to do."""
    return records.record_rows(session, asha.id, today, load_rules(), lang)


@router.post("", response_model=BabyDetail, status_code=201)
def register_baby(
    request: RegisterBaby,
    lang: Lang = "hi",
    session: Session = Depends(get_session),
    today: date = Depends(get_today),
    now: datetime = Depends(get_now),
    asha: Asha = Depends(current_asha),
) -> BabyDetail:
    try:
        home = registration.register(session, asha, request, today, now, lang)
    except registration.Refused as error:
        raise _refused(error) from None
    return registration.detail(session, home, today, now, load_rules(), lang)


@router.get("/{household_id}", response_model=BabyDetail)
def get_baby(
    household_id: int,
    lang: Lang = "hi",
    session: Session = Depends(get_session),
    today: date = Depends(get_today),
    now: datetime = Depends(get_now),
    asha: Asha = Depends(current_asha),
) -> BabyDetail:
    home = owned_household(session, asha, household_id)
    return registration.detail(session, home, today, now, load_rules(), lang)


@router.get("/{household_id}/visits", response_model=list[SavedVisitRow])
def list_saved_visits(
    household_id: int,
    session: Session = Depends(get_session),
    asha: Asha = Depends(current_asha),
) -> list[SavedVisitRow]:
    return records.saved_visits(session, owned_household(session, asha, household_id))


# HBYC visits, weights and vaccines, as she writes them. No schedule comes from these.


@router.get("/{household_id}/entries", response_model=list[CareEntryOut])
def list_baby_entries(
    household_id: int,
    session: Session = Depends(get_session),
    asha: Asha = Depends(current_asha),
) -> list[CareEntryOut]:
    return mothers.baby_entries(session, owned_household(session, asha, household_id))


@router.post("/{household_id}/entries", response_model=CareEntryOut, status_code=201)
def add_baby_entry(
    household_id: int,
    request: BabyEntry,
    session: Session = Depends(get_session),
    today: date = Depends(get_today),
    now: datetime = Depends(get_now),
    asha: Asha = Depends(current_asha),
) -> CareEntryOut:
    home = owned_household(session, asha, household_id)
    try:
        return mothers.add_baby_entry(session, asha, home, request, today, now)
    except registration.Refused as error:
        raise _refused(error) from None


# POST, not PATCH: the app has no update or delete methods. Every change here is audited.


@router.post("/{household_id}/edit", response_model=BabyDetail)
def edit_baby(
    household_id: int,
    request: EditBaby,
    lang: Lang = "hi",
    session: Session = Depends(get_session),
    today: date = Depends(get_today),
    now: datetime = Depends(get_now),
    asha: Asha = Depends(current_asha),
) -> BabyDetail:
    home = owned_household(session, asha, household_id)
    try:
        registration.edit(session, asha, home, request, now)
    except registration.Refused as error:
        raise _refused(error) from None
    return registration.detail(session, home, today, now, load_rules(), lang)


@router.post("/{household_id}/correct", response_model=BabyDetail)
def correct_baby(
    household_id: int,
    request: CorrectBaby,
    lang: Lang = "hi",
    session: Session = Depends(get_session),
    today: date = Depends(get_today),
    now: datetime = Depends(get_now),
    asha: Asha = Depends(current_asha),
) -> BabyDetail:
    home = owned_household(session, asha, household_id)
    try:
        registration.correct(session, asha, home, request, today, now)
    except registration.Refused as error:
        raise _refused(error) from None
    return registration.detail(session, home, today, now, load_rules(), lang)


@router.get("/{household_id}/form.pdf", response_class=Response)
def form_pdf(
    household_id: int,
    lang: Lang = "hi",
    session: Session = Depends(get_session),
    today: date = Depends(get_today),
    asha: Asha = Depends(current_asha),
) -> Response:
    """The home visit form, filled from this baby's saved visits. Reads only."""
    home = owned_household(session, asha, household_id)
    try:
        pdf = render_pdf(to_html(build_form(session, home, asha, load_rules(), lang)))
    except FormFormatError as exc:
        logger.error("form PDF: %s", exc)  # about the format file only
        raise HTTPException(status_code=503, detail={"code": "form_format"}) from None
    except PdfUnavailable as exc:
        logger.error("form PDF: the PDF engine cannot run: %s", exc)
        raise HTTPException(status_code=503, detail={"code": "pdf_unavailable"}) from None
    name = f"HBNC_form_{home.id}_{today.isoformat()}.pdf"
    return Response(pdf, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store",
    })
