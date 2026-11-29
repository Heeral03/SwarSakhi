"""Mothers' profiles. Every route needs a session and checks the woman is on her list."""

from datetime import date, datetime

from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.db import get_session
from app.models import Asha, Mother
from app.routers.deps import current_asha
from app.routers.households import _refused, get_now, get_today
from app.schemas import CareEntryOut, MotherDetail, MotherEntry, MotherRow, RecordDelivery, RegisterPregnancy
from app.services import mothers, registration
from app.services.names import Lang
from app.services.rules import load_rules

router = APIRouter(prefix="/api/mothers", tags=["mothers"], dependencies=[Depends(current_asha)])


def _hers(
    mother_id: int, session: Session = Depends(get_session), asha: Asha = Depends(current_asha)
) -> Mother:
    try:
        return mothers.owned(session, asha, mother_id)
    except registration.Refused as error:
        raise _refused(error) from None  # the same 404 as a profile that does not exist


@router.get("", response_model=list[MotherRow])
def list_mothers(
    lang: Lang = "hi", session: Session = Depends(get_session), asha: Asha = Depends(current_asha)
) -> list[MotherRow]:
    return mothers.mother_rows(session, asha.id, lang)


@router.post("", response_model=MotherDetail, status_code=201)
def register_pregnancy(
    request: RegisterPregnancy,
    lang: Lang = "hi",
    session: Session = Depends(get_session),
    today: date = Depends(get_today),
    now: datetime = Depends(get_now),
    asha: Asha = Depends(current_asha),
) -> MotherDetail:
    try:
        mother = mothers.register_pregnancy(session, asha, request, today, now, lang)
    except registration.Refused as error:
        raise _refused(error) from None
    return mothers.detail(session, mother, today, load_rules(), lang)


@router.get("/{mother_id}", response_model=MotherDetail)
def get_mother(
    lang: Lang = "hi",
    mother: Mother = Depends(_hers),
    session: Session = Depends(get_session),
    today: date = Depends(get_today),
) -> MotherDetail:
    return mothers.detail(session, mother, today, load_rules(), lang)


@router.post("/{mother_id}/delivery", response_model=MotherDetail)
def record_delivery(
    request: RecordDelivery,
    lang: Lang = "hi",
    mother: Mother = Depends(_hers),
    session: Session = Depends(get_session),
    today: date = Depends(get_today),
    now: datetime = Depends(get_now),
) -> MotherDetail:
    try:
        mothers.record_delivery(session, mother, request, today, now)
    except registration.Refused as error:
        raise _refused(error) from None
    return mothers.detail(session, mother, today, load_rules(), lang)


@router.post("/{mother_id}/entries", response_model=CareEntryOut, status_code=201)
def add_entry(
    request: MotherEntry,
    mother: Mother = Depends(_hers),
    session: Session = Depends(get_session),
    today: date = Depends(get_today),
    now: datetime = Depends(get_now),
    asha: Asha = Depends(current_asha),
) -> CareEntryOut:
    try:
        return mothers.add_mother_entry(session, asha, mother, request, today, now)
    except registration.Refused as error:
        raise _refused(error) from None
