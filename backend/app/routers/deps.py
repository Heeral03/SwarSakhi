"""Who is logged in, and what belongs to them. Every route with data goes through here."""

from fastapi import Depends, HTTPException, Request
from sqlmodel import Session

from app.db import get_session
from app.models import Asha, Household, RevokedSession, Visit
from app.services.auth import read_token

SESSION_COOKIE = "asha_session"


def current_asha(request: Request, session: Session = Depends(get_session)) -> Asha:
    found = read_token(request.cookies.get(SESSION_COOKIE, ""))
    if found:
        asha_id, _, token_id = found
        if session.get(RevokedSession, token_id) is None and (asha := session.get(Asha, asha_id)):
            return asha
    raise HTTPException(status_code=401, detail="Please log in.")


# Another ASHA's record gets the same 404 as one that does not exist, so nothing leaks.


def owned_household(session: Session, asha: Asha, household_id: int) -> Household:
    home = session.get(Household, household_id)
    if home is None or home.asha_id != asha.id:
        raise HTTPException(status_code=404, detail="Unknown household.")
    return home


def owned_visit(session: Session, asha: Asha, visit_id: int) -> tuple[Visit, Household]:
    """A saved visit, only if both the visit and its baby are hers."""
    visit = session.get(Visit, visit_id)
    if visit is not None and visit.status == "saved" and visit.asha_id == asha.id:
        home = session.get(Household, visit.household_id)
        if home is not None and home.asha_id == asha.id:
            return visit, home
    raise HTTPException(status_code=404, detail="Unknown visit.")
