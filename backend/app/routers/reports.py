"""Report routes. Counts only."""

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session

from app.db import get_session
from app.models import Asha
from app.routers.deps import current_asha
from app.routers.households import get_today
from app.schemas import MonthlySummary, ReportVisit
from app.services.monthly_summary import month_visits, monthly_summary
from app.services.names import Lang
from app.services.rules import load_rules

router = APIRouter(prefix="/api/reports", tags=["reports"], dependencies=[Depends(current_asha)])


_MONTH = Query(default=None, pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")


@router.get("/visits", response_model=list[ReportVisit])
def visits_of_month(
    month: str | None = _MONTH,
    lang: Lang = "hi",
    session: Session = Depends(get_session),
    today: date = Depends(get_today),
    asha: Asha = Depends(current_asha),
) -> list[ReportVisit]:
    return month_visits(session, asha.id, month or today.strftime("%Y-%m"), lang=lang)


@router.get("/monthly", response_model=MonthlySummary)
def monthly(
    month: str | None = _MONTH,
    session: Session = Depends(get_session),
    today: date = Depends(get_today),
    asha: Asha = Depends(current_asha),
) -> MonthlySummary:
    return monthly_summary(session, asha.id, month or today.strftime("%Y-%m"), today, load_rules())
