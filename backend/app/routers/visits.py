"""Visit routes. Extraction saves nothing. Confirm saves. Nothing here updates or deletes a visit."""

import logging
import math

from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.db import get_session
from app.models import Household, Visit
from app.routers.households import get_today
from app.schemas import (
    ConfirmRequest,
    ConfirmResponse,
    ExtractionResult,
    ExtractRequest,
    SavedVisit,
    VisitOutput,
)
from app.services.confirm import check_confirmation
from app.services.extraction import extract
from app.services.llm_client import ExtractionClient, ExtractionError, RateLimited, get_llm_client
from app.services.output_blocks import Lang
from app.services.rules import load_rules
from app.services.scheduling import visit_days
from app.services.visits import read_visit, save_visit, visit_output

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/visits", tags=["visits"])


# A plain `def`: the client blocks while it waits, so FastAPI runs this in a worker thread.
@router.post("/extract", response_model=ExtractionResult)
def extract_visit(
    request: ExtractRequest, client: ExtractionClient = Depends(get_llm_client)
) -> ExtractionResult:
    try:
        return extract(request.recap_text, request.visit_day, client)
    except RateLimited as exc:
        wait = max(1, math.ceil(exc.wait_seconds))
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit reached. Please wait {wait} seconds.",
            headers={"Retry-After": str(wait)},
        ) from None
    except ExtractionError as exc:
        logger.error("extraction failed: %s", exc)  # these messages hold no recap text
        raise HTTPException(
            status_code=502, detail="Could not read the recap. Please try again."
        ) from None


_ALREADY_SAVED = "This visit is already saved."


def _saved_visit(session: Session, visit_id: int) -> Visit:
    visit = session.get(Visit, visit_id)
    if visit is None or visit.status != "saved":
        raise HTTPException(status_code=404, detail="Unknown visit.")
    return visit


@router.post("/confirm", response_model=ConfirmResponse)
def confirm_visit(
    request: ConfirmRequest,
    session: Session = Depends(get_session),
    today: date = Depends(get_today),
) -> ConfirmResponse:
    rules = load_rules()
    home = session.get(Household, request.household_id)
    if home is None:
        raise HTTPException(status_code=404, detail="Unknown household.")
    if request.visit_day not in visit_days(home.delivery_type, rules):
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
    session: Session = Depends(get_session),
    today: date = Depends(get_today),
) -> SavedVisit:
    visit = _saved_visit(session, visit_id)
    return read_visit(session, visit, session.get(Household, visit.household_id), today, load_rules())


@router.get("/{visit_id}/output", response_model=VisitOutput)
def get_output(
    visit_id: int,
    lang: Lang = "en",
    session: Session = Depends(get_session),
    today: date = Depends(get_today),
) -> VisitOutput:
    visit = _saved_visit(session, visit_id)
    home = session.get(Household, visit.household_id)
    return visit_output(session, visit, home, today, load_rules(), lang)
