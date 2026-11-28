"""Household routes. Due dates come from scheduling.py: plain code, never the LLM."""

from datetime import date

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from app.db import get_session
from app.models import Asha, Household, Visit
from app.routers.deps import current_asha
from app.schemas import DueState, HouseholdSummary
from app.services.scheduling import next_visit

router = APIRouter(prefix="/api/households", tags=["households"], dependencies=[Depends(current_asha)])

_DUE_STATE: dict[str, DueState] = {"overdue": "overdue", "due_today": "due", "upcoming": "later"}
_ORDER: dict[DueState, int] = {"overdue": 0, "due": 1, "later": 2}


def get_today() -> date:
    """Dependency, so tests can fix the date."""
    return date.today()


@router.get("", response_model=list[HouseholdSummary])
def list_households(
    session: Session = Depends(get_session),
    today: date = Depends(get_today),
    asha: Asha = Depends(current_asha),
) -> list[HouseholdSummary]:
    """Her babies, each with the next visit not yet saved. Overdue first, then due, then later."""
    done: dict[int, set[int]] = {}
    for visit in session.exec(select(Visit).where(Visit.status == "saved", Visit.asha_id == asha.id)):
        done.setdefault(visit.household_id, set()).add(visit.visit_day)

    summaries = []
    for home in session.exec(select(Household).where(Household.asha_id == asha.id)):
        visit = next_visit(home.delivery_type, home.birth_date, done.get(home.id, set()), today)
        if visit is None:  # every scheduled visit is saved
            continue
        summaries.append(
            HouseholdSummary(
                **home.model_dump(exclude={"birth_date"}),
                age_days=(today - home.birth_date).days,
                next_visit_day=visit.visit_day,
                next_visit_due=visit.due_date,
                due_state=_DUE_STATE[visit.state],
            )
        )
    return sorted(summaries, key=lambda s: (_ORDER[s.due_state], s.next_visit_due, s.id))
