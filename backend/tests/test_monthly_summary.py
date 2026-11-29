"""P7 step 3: the monthly counts. Plain code over a small temporary database."""

from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, create_engine
from sqlmodel.pool import StaticPool

from app.db import create_db_and_tables, get_session
from app.main import app
from app.models import Household, Visit, VisitField
from app.routers.households import get_today
from app.services.monthly_summary import monthly_summary
from app.services.rules import load_rules
from tests.conftest import TEST_ASHA_ID, sign_in

TODAY = date(2026, 3, 20)
IST = timezone(timedelta(hours=5, minutes=30))
URL = "/api/reports/monthly"
ZEROS = {"visits_done": 0, "babies_visited": 0, "danger_sign_present": 0, "with_not_taken": 0}


@pytest.fixture
def session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    create_db_and_tables(engine)
    with Session(engine) as db:
        yield db


def baby(session, days_old=60, *, closed=False, asha_id=TEST_ASHA_ID) -> int:
    home = Household(mother_name="M", baby_name="B", village="V", delivery_type="institutional",
                     birth_date=TODAY - timedelta(days=days_old), asha_id=asha_id, hbnc_closed=closed or None)
    session.add(home)
    session.commit()
    return home.id


def visit(session, home_id, day, when="2026-03-10T06:00", *, fields=(), asha_id=TEST_ASHA_ID, status="saved"):
    row = Visit(household_id=home_id, visit_day=day, status=status, asha_id=asha_id,
                saved_at=datetime.fromisoformat(when).replace(tzinfo=timezone.utc))
    session.add(row)
    session.commit()
    for key, values in fields:
        session.add(VisitField(visit_id=row.id, field_key=key, **values))
    session.commit()


DANGER_YES = ("baby_danger_signs", {"polarity": "present", "source": "typed_edit"})
DANGER_NO = ("baby_danger_signs", {"polarity": "absent", "source": "ai_verified"})
NOT_TAKEN = ("baby_temperature", {"source": "skipped"})
ALSO_NOT_TAKEN = ("cord", {"source": "skipped"})


def count(session, month="2026-03", zone=IST):
    return monthly_summary(session, TEST_ASHA_ID, month, TODAY, load_rules(), zone).model_dump()


def test_visits_done_in_the_month(session) -> None:
    home = baby(session)
    visit(session, home, 3, "2026-03-01T06:00")
    visit(session, home, 7, "2026-03-15T06:00")
    visit(session, home, 14, "2026-02-10T06:00")
    visit(session, home, 21, "2025-03-10T06:00")  # same month, another year
    visit(session, home, 28, status="draft")
    assert count(session)["visits_done"] == 2
    assert count(session, "2026-02")["visits_done"] == 1


def test_a_month_starts_and_ends_at_local_midnight(session) -> None:
    home = baby(session)
    visit(session, home, 3, "2026-02-28T19:00")  # 00:30 on 1 March in India
    visit(session, home, 7, "2026-03-31T19:00")  # 00:30 on 1 April in India
    assert (count(session)["visits_done"], count(session, "2026-04")["visits_done"]) == (1, 1)
    assert count(session, zone=timezone.utc)["visits_done"] == 1


def test_babies_visited_counts_each_baby_once(session) -> None:
    one, two, _ = baby(session), baby(session), baby(session)
    visit(session, one, 3), visit(session, one, 7), visit(session, two, 3)
    assert (count(session)["babies_visited"], count(session)["visits_done"]) == (2, 3)


def test_visits_that_recorded_a_danger_sign_as_present(session) -> None:
    home = baby(session)
    visit(session, home, 3, fields=[DANGER_YES])
    visit(session, home, 7, fields=[DANGER_NO])
    visit(session, home, 14, fields=[("baby_danger_signs", {"source": "skipped"})])
    # Another yes/no field answered "present" is not a danger sign.
    visit(session, home, 21, fields=[("mother_bleeding", {"polarity": "present"})])
    visit(session, home, 28, "2026-02-10T06:00", fields=[DANGER_YES])
    assert count(session)["danger_sign_present"] == 1


def test_visits_with_something_not_taken_count_once_each(session) -> None:
    home = baby(session)
    visit(session, home, 3, fields=[NOT_TAKEN, ALSO_NOT_TAKEN])
    visit(session, home, 7, fields=[NOT_TAKEN])
    visit(session, home, 14, fields=[("cord", {"source": "ai_verified"})])
    assert count(session)["with_not_taken"] == 2


def test_overdue_now_comes_from_the_schedule(session) -> None:
    ten = baby(session, 10)  # days 3 and 7 are past
    assert count(session)["overdue_now"] == 2
    visit(session, ten, 3)
    assert count(session)["overdue_now"] == 1
    baby(session, 3)  # day 3 is due today, not overdue
    assert count(session)["overdue_now"] == 1
    baby(session, 50, closed=True)  # no visits are made for this one
    assert count(session)["overdue_now"] == 1
    # Today's number, whichever month is being looked at.
    assert count(session, "2025-01")["overdue_now"] == 1


def test_a_baby_past_42_days_keeps_its_missed_visits_in_the_count(session) -> None:
    baby(session, 60)
    assert count(session)["overdue_now"] == len(load_rules()["visit_days"]["institutional"])


def test_a_month_with_no_data_is_all_zeros(session) -> None:
    assert count(session, "2019-07") == {"month": "2019-07", "as_of": TODAY, "overdue_now": 0, **ZEROS}


def test_only_her_babies_and_visits_are_counted(session) -> None:
    mine = baby(session, 3)
    theirs = baby(session, 10, asha_id=2)
    visit(session, theirs, 3, fields=[DANGER_YES, NOT_TAKEN], asha_id=2)
    visit(session, theirs, 7, asha_id=TEST_ASHA_ID)  # wrong owner on the baby
    visit(session, mine, 7, asha_id=2)  # wrong owner on the visit
    assert {k: v for k, v in count(session).items() if k in ZEROS} == ZEROS
    assert count(session)["overdue_now"] == 0


@pytest.fixture
def api(session):
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_today] = lambda: TODAY
    sign_in()
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_the_route_defaults_to_this_month(api, session) -> None:
    visit(session, baby(session), 3, "2026-03-10T06:00")
    body = api.get(URL).json()
    assert (body["month"], body["as_of"], body["visits_done"]) == ("2026-03", "2026-03-20", 1)
    assert api.get(URL, params={"month": "2026-02"}).json()["visits_done"] == 0


@pytest.mark.parametrize("bad", ["2026-13", "2026-00", "2026-3", "03-2026", "2026-03-01", "x", ""])
def test_a_bad_month_is_422(api, bad) -> None:
    assert api.get(URL, params={"month": bad}).status_code == 422


# --- the visits of a month, to copy into the government app one by one ---

VISITS_URL = "/api/reports/visits"


def test_the_month_lists_its_saved_visits_newest_first_with_the_mother(api, session) -> None:
    one, two = baby(session), baby(session)
    visit(session, one, 3, "2026-03-02T06:00")
    visit(session, two, 7, "2026-03-15T06:00")
    visit(session, one, 7, "2026-02-10T06:00")
    visit(session, one, 14, "2026-03-18T06:00", status="draft")
    rows = api.get(VISITS_URL, params={"month": "2026-03"}).json()
    assert [(r["household_id"], r["visit_day"], r["saved_on"]) for r in rows] == [
        (two, 7, "2026-03-15"), (one, 3, "2026-03-02")]
    assert set(rows[0]) == {
        "visit_id", "household_id", "visit_day", "saved_on", "mother_name", "baby_name", "twin_order",
        "display_name", "mother_display_name", "display_village",
    }
    assert rows[0]["mother_name"] == "M"
    assert len(rows) == count(session)["visits_done"]  # the list and the count agree


def test_the_visit_list_defaults_to_this_month_and_holds_only_hers(api, session) -> None:
    visit(session, baby(session, asha_id=2), 3, asha_id=2)
    mine = baby(session)
    visit(session, mine, 3)
    visit(session, mine, 7, asha_id=2)
    assert [(r["household_id"], r["visit_day"]) for r in api.get(VISITS_URL).json()] == [(mine, 3)]
    assert api.get(VISITS_URL, params={"month": "2019-07"}).json() == []
    assert api.get(VISITS_URL, params={"month": "x"}).status_code == 422
