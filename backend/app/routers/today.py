"""The Today page's one request. Reads only."""

from datetime import date

from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.db import get_session
from app.models import Asha
from app.routers.deps import current_asha
from app.routers.households import get_today
from app.schemas import TodayView
from app.services.names import Lang
from app.services.rules import load_rules
from app.services.today import today_view

router = APIRouter(prefix="/api/today", tags=["today"], dependencies=[Depends(current_asha)])


@router.get("", response_model=TodayView)
def get_today_view(
    lang: Lang = "hi",
    session: Session = Depends(get_session),
    today: date = Depends(get_today),
    asha: Asha = Depends(current_asha),
) -> TodayView:
    return today_view(session, asha.id, today, load_rules(), lang)
