"""Visit routes. Extraction saves nothing. Confirm saves. Nothing here updates or deletes a visit."""

import logging
import math

from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.db import get_session
from app.models import Asha, Household, Visit
from app.routers.deps import current_asha, owned_household, owned_visit
from app.routers.households import get_now, get_today
from app.schemas import (
    ConfirmRequest,
    ConfirmResponse,
    ExtractionResult,
    ExtractRequest,
    FormAnswerIn,
    FormAnswerSaved,
    SavedVisit,
    VisitOutput,
    VisitRecords,
)
from app.services.annexure import FormFormatError, load_form
from app.services.form_answers import BadAnswer, set_answer, warnings_for
from app.services.confirm import check_confirmation
from app.services.daily_cap import CappedClient, DailyCapReached
from app.services.extraction import extract
from app.services.llm_client import ExtractionClient, ExtractionError, KeyNotSet, RateLimited, get_llm_client
from app.services.output_blocks import Lang
from app.services.names import Lang as RecordLang
from app.services.rules import load_rules
from app.services.scheduling import visit_days
from app.services.visit_records import visit_records
from app.services.visits import read_visit, save_visit, visit_output

logger = logging.getLogger(__name__)

# Every route here needs a session, extraction too: it spends API quota.
router = APIRouter(prefix="/api/visits", tags=["visits"], dependencies=[Depends(current_asha)])


# A plain `def`: the client blocks while it waits, so FastAPI runs this in a worker thread.
@router.post("/extract", response_model=ExtractionResult)
def extract_visit(
    request: ExtractRequest,
    client: ExtractionClient = Depends(get_llm_client),
    session: Session = Depends(get_session),
    today: date = Depends(get_today),
) -> ExtractionResult:
    try:
        # extract() only calls the model when the cache has no reply, so only those count.
        return extract(request.recap_text, request.visit_day, CappedClient(client, session, today))
    except DailyCapReached:
        # A code, so the screen can say it in the ASHA's language.
        raise HTTPException(status_code=429, detail={"code": "daily_cap"}) from None
    except RateLimited as exc:
        wait = max(1, math.ceil(exc.wait_seconds))
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit reached. Please wait {wait} seconds.",
            headers={"Retry-After": str(wait)},
        ) from None
    except KeyNotSet:
        raise HTTPException(status_code=503, detail={"code": "key_not_set"}) from None
    except ExtractionError as exc:
        logger.error("extraction failed: %s", exc)  # these messages hold no recap text
        raise HTTPException(
            status_code=502, detail="Could not read the recap. Please try again."
        ) from None


_ALREADY_SAVED = "This visit is already saved."


@router.post("/confirm", response_model=ConfirmResponse)
def confirm_visit(
    request: ConfirmRequest,
    session: Session = Depends(get_session),
    today: date = Depends(get_today),
    asha: Asha = Depends(current_asha),
) -> ConfirmResponse:
    rules = load_rules()
    home = owned_household(session, asha, request.household_id)
    if home.hbnc_closed or request.visit_day not in visit_days(home.delivery_type, rules):
        raise HTTPException(status_code=422, detail=[{"field": None, "problem": "not_a_visit_day"}])
    saved = select(Visit).where(
        Visit.household_id == home.id, Visit.visit_day == request.visit_day, Visit.status == "saved"
    )
    if session.exec(saved).first():
        raise HTTPException(status_code=409, detail=_ALREADY_SAVED)

    rebuilt, problems = check_confirmation(request, rules)
    if problems:
        # Field ids and problem codes only, never recap words.
        raise HTTPException(status_code=422, detail=[problem._asdict() for problem in problems])
    try:
        return save_visit(session, home, request, rebuilt, today, rules)
    except IntegrityError:  # saved by another request a moment ago
        session.rollback()
        raise HTTPException(status_code=409, detail=_ALREADY_SAVED) from None


@router.get("/{visit_id}", response_model=SavedVisit)
def get_visit(
    visit_id: int,
    lang: RecordLang = "hi",
    session: Session = Depends(get_session),
    today: date = Depends(get_today),
    asha: Asha = Depends(current_asha),
) -> SavedVisit:
    visit, home = owned_visit(session, asha, visit_id)
    return read_visit(session, visit, home, today, load_rules(), lang)


@router.get("/{visit_id}/output", response_model=VisitOutput)
def get_output(
    visit_id: int,
    lang: Lang = "en",
    session: Session = Depends(get_session),
    today: date = Depends(get_today),
    asha: Asha = Depends(current_asha),
) -> VisitOutput:
    visit, home = owned_visit(session, asha, visit_id)
    return visit_output(session, visit, home, today, load_rules(), lang)


@router.get("/{visit_id}/records", response_model=VisitRecords)
def get_records(
    visit_id: int,
    lang: RecordLang = "hi",
    session: Session = Depends(get_session),
    today: date = Depends(get_today),
    asha: Asha = Depends(current_asha),
) -> VisitRecords:
    """Five views of one saved visit. Reads only."""
    visit, home = owned_visit(session, asha, visit_id)
    try:
        return visit_records(session, visit, home, today, load_rules(), lang=lang)
    except FormFormatError as exc:
        logger.error("visit records: %s", exc)  # about the format file only
        raise HTTPException(status_code=503, detail={"code": "form_format"}) from None


@router.post("/{visit_id}/form-answers", response_model=FormAnswerSaved)
def save_form_answer(
    visit_id: int,
    request: FormAnswerIn,
    session: Session = Depends(get_session),
    now: datetime = Depends(get_now),
    asha: Asha = Depends(current_asha),
) -> FormAnswerSaved:
    """One form question she answered herself, or cleared. No AI. No saved field changes."""
    visit, _home = owned_visit(session, asha, visit_id)
    try:
        value = set_answer(session, visit, load_form(load_rules()), request.key, request.value, now)
    except BadAnswer as error:
        raise HTTPException(status_code=422, detail=error.detail) from None
    except FormFormatError as exc:
        logger.error("form answers: %s", exc)  # about the format file only
        raise HTTPException(status_code=503, detail={"code": "form_format"}) from None
    return FormAnswerSaved(key=request.key, value=value, warnings=warnings_for(request.key, value))
