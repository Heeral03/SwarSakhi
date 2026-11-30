"""FastAPI application entry point. Run with: uvicorn app.main:app (from backend/)."""

import logging
from pathlib import Path
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlmodel import Session

from app.config import get_settings
from app.db import create_db_and_tables, engine
from app.routers import auth, followups, form, households, mothers, numbers, reports, today, visits
from app.schemas import HealthResponse
from app.services.auth import check_secret
from app.services.mothers import link_mothers
from app.web import serve_app

# Shows INFO lines such as LLM token usage. Recap text is never logged.
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    check_secret()  # fail at start, not at the first login
    create_db_and_tables()
    with Session(engine) as session:
        link_mothers(session)  # babies saved before mothers had profiles
    yield


app = FastAPI(title="SwarSakhi API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    # The UI shows how long to wait after a 429, and keeps the PDF's file name.
    expose_headers=["Retry-After", "Content-Disposition"],
)


@app.exception_handler(RequestValidationError)
async def invalid_request(_request: Request, error: RequestValidationError) -> JSONResponse:
    """422 without the values that were sent, so a PIN or a recap is never echoed back."""
    detail = [{key: item[key] for key in ("type", "loc", "msg")} for item in error.errors()]
    return JSONResponse(status_code=422, content={"detail": detail})


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok")


app.include_router(auth.router)
app.include_router(households.router)
app.include_router(mothers.router)
app.include_router(visits.router)
app.include_router(followups.router)
app.include_router(form.router)
app.include_router(numbers.router)
app.include_router(reports.router)
app.include_router(today.router)

# Last, so the API routes above come first. The Docker image has the build here.
serve_app(app, Path(__file__).resolve().parents[2] / "web")
