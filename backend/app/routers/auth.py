"""Demo login. The session is a signed token in an httpOnly cookie."""

import re

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlmodel import Session, select

from app.db import get_session
from app.demo import DEMO_ASHAS
from app.models import Asha, RevokedSession
from app.routers.deps import SESSION_COOKIE, current_asha
from app.schemas import DemoAccount, LoginRequest, Me
from app.services import auth

router = APIRouter(prefix="/api/auth", tags=["auth"])

_WRONG = "Wrong name or PIN."  # the same for an unknown user and a wrong PIN


def _me(asha: Asha) -> Me:
    return Me(asha_id=asha.id, name=asha.name, village_or_ward=asha.village_or_ward)


def _is_https(request: Request) -> bool:
    # The tunnel ends HTTPS before the request gets here. Trusting this header can only
    # make the cookie stricter.
    forwarded = request.headers.get("x-forwarded-proto", "")
    return request.url.scheme == "https" or forwarded.split(",")[0].strip() == "https"


@router.post("/login", response_model=Me)
def login(
    body: LoginRequest, request: Request, response: Response, session: Session = Depends(get_session)
) -> Me:
    asha = session.get(Asha, body.asha_id)
    lock = auth.DEMO_LOCK_SECONDS if asha and asha.is_demo else auth.LOCK_SECONDS
    if wait := auth.limiter.start(body.asha_id, lock):
        raise HTTPException(
            status_code=429, detail=f"Too many tries. Please wait {wait} seconds.",
            headers={"Retry-After": str(wait)},
        )
    if re.fullmatch(r"[0-9]{4}", body.pin) is None:
        raise HTTPException(status_code=401, detail=_WRONG)
    if not auth.pin_matches(asha.pin_hash if asha else None, body.pin):
        raise HTTPException(status_code=401, detail=_WRONG)
    auth.limiter.succeeded(body.asha_id)
    response.set_cookie(
        SESSION_COOKIE, auth.make_token(asha.id), max_age=auth.SESSION_SECONDS,
        httponly=True, samesite="strict", secure=_is_https(request), path="/",
    )
    return _me(asha)


@router.get("/me", response_model=Me)
def me(asha: Asha = Depends(current_asha)) -> Me:
    return _me(asha)


@router.post("/logout", status_code=204)
def logout(request: Request, session: Session = Depends(get_session)) -> Response:
    """Ends this session only. Fine to call without one."""
    if found := auth.read_token(request.cookies.get(SESSION_COOKIE, "")):
        _, expires, token_id = found
        session.merge(RevokedSession(token_id=token_id, expires_at=expires))
        session.commit()
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response


@router.get("/demo-accounts", response_model=list[DemoAccount])
def demo_accounts(session: Session = Depends(get_session)) -> list[DemoAccount]:
    """Public: the seeded demo logins and their mock PINs. No other account is ever listed."""
    pins = {(d.name, d.village_or_ward): d.pin for d in DEMO_ASHAS}
    rows = session.exec(select(Asha).where(Asha.is_demo == True).order_by(Asha.id))  # noqa: E712
    return [
        DemoAccount(**_me(asha).model_dump(), pin=pin)
        for asha in rows
        if (pin := pins.get((asha.name, asha.village_or_ward)))
    ]
