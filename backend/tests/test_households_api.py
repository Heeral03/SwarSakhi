from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

from app.db import get_session
from app.main import app
from app.models import Household, Visit
from app.routers.households import get_today
from tests.conftest import TEST_ASHA_ID, sign_in

TODAY = date(2026, 3, 20)


@pytest.fixture
def session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as db:
        yield db


@pytest.fixture
def get(session):
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_today] = lambda: TODAY
    sign_in()
    yield lambda: TestClient(app).get("/api/households")
    app.dependency_overrides.clear()


def add(session, name: str, days_old: int, delivery: str = "institutional") -> Household:
    row = Household(
        mother_name=f"Mother {name}", baby_name=name, village="V",
        delivery_type=delivery, birth_date=TODAY - timedelta(days=days_old), asha_id=TEST_ASHA_ID,
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def test_shape_age_and_next_visit(session, get) -> None:
    row = add(session, "A", 3)
    response = get()
    assert response.status_code == 200
    assert response.json() == [
        {
            "id": row.id, "mother_name": "Mother A", "baby_name": "A", "twin_order": None, "village": "V",
            "mother_id": None, "baby_sex": None,
            "display_name": "A", "mother_display_name": "Mother A", "display_village": "V",
            "delivery_type": "institutional", "age_days": 3, "next_visit_day": 3,
            "next_visit_due": TODAY.isoformat(), "due_state": "due",
        }
    ]


def test_overdue_first_then_due_then_later(session, get) -> None:
    add(session, "later", 1)
    add(session, "due", 3)
    add(session, "overdue-new", 5)
    add(session, "overdue-old", 9)
    rows = get().json()
    assert [(r["baby_name"], r["due_state"]) for r in rows] == [
        ("overdue-old", "overdue"), ("overdue-new", "overdue"), ("due", "due"), ("later", "later"),
    ]


def test_only_saved_visits_count_as_done(session, get) -> None:
    row = add(session, "A", 7)
    session.add(Visit(household_id=row.id, visit_day=3, status="saved", asha_id=TEST_ASHA_ID))
    session.add(Visit(household_id=row.id, visit_day=7, status="draft", asha_id=TEST_ASHA_ID))
    session.commit()
    assert [(r["next_visit_day"], r["due_state"]) for r in get().json()] == [(7, "due")]


def test_household_with_every_visit_saved_is_left_out(session, get) -> None:
    row = add(session, "A", 50)
    for day in (3, 7, 14, 21, 28, 42):
        session.add(Visit(household_id=row.id, visit_day=day, status="saved", asha_id=TEST_ASHA_ID))
    session.commit()
    assert get().json() == []


def test_empty(get) -> None:
    assert get().json() == []
