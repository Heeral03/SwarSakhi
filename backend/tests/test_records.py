"""P7 step 0c: the records list holds every one of her babies, each with a status."""

from datetime import timedelta

import pytest

from app.models import Household, Visit
from tests.test_register import TODAY, URL, api, clock, other_asha, register, session  # noqa: F401

RECORDS = f"{URL}/records"
ALL_DAYS = (3, 7, 14, 21, 28, 42)


def add(session, name, days_old, *, saved=(), closed=False, asha_id=1) -> int:
    home = Household(mother_name=f"माँ {name}", baby_name=name, village="V", delivery_type="institutional",
                     birth_date=TODAY - timedelta(days=days_old), asha_id=asha_id, hbnc_closed=closed or None)
    session.add(home)
    session.commit()
    for day in saved:
        session.add(Visit(household_id=home.id, visit_day=day, status="saved", asha_id=asha_id))
    session.commit()
    return home.id


def records(api) -> dict[str, dict]:
    response = api.get(RECORDS)
    assert response.status_code == 200, response.text
    return {row["baby_name"]: row for row in response.json()}


def test_a_row_holds_what_the_list_shows(api, session) -> None:
    baby_id = add(session, "A", 3)
    assert records(api)["A"] == {
        "id": baby_id, "mother_name": "माँ A", "baby_name": "A", "twin_order": None, "age_days": 3,
        "mother_id": None, "baby_sex": None, "birth_date": (TODAY - timedelta(days=3)).isoformat(),
        "display_name": "A", "mother_display_name": "माँ A", "display_village": "V",
        "status": "pending", "next_visit_day": 3, "next_visit_due": TODAY.isoformat(),
        "last_visit_day": None, "last_visit_on": None,
    }


def test_a_baby_with_only_later_visits_is_pending(api, session) -> None:
    add(session, "new", 0)
    assert records(api)["new"]["status"] == "pending"


def test_a_baby_with_every_visit_saved_is_listed_as_all_done(api, session) -> None:
    add(session, "done", 20, saved=ALL_DAYS)
    assert api.get(URL).json() == []  # not on Today
    row = records(api)["done"]
    assert (row["status"], row["next_visit_day"], row["next_visit_due"]) == ("all_done", None, None)


def test_all_saved_stays_all_done_after_42_days(api, session) -> None:
    add(session, "old done", 60, saved=ALL_DAYS)
    assert records(api)["old done"]["status"] == "all_done"


@pytest.mark.parametrize(("days_old", "status"), [(42, "pending"), (43, "over_42"), (300, "over_42")])
def test_a_baby_past_42_days_with_visits_left_is_listed_as_over(api, session, days_old, status) -> None:
    add(session, "A", days_old, saved=(3, 7))
    assert records(api)["A"]["status"] == status


def test_a_closed_baby_is_listed_with_no_next_visit(api, session) -> None:
    made = register(api, days_old=50)
    assert made["hbnc_closed"] and api.get(URL).json() == []
    (row,) = api.get(RECORDS).json()
    assert (row["id"], row["status"], row["next_visit_day"]) == (made["id"], "over_42", None)


def test_pending_babies_come_first_by_due_date(api, session) -> None:
    add(session, "finished", 20, saved=ALL_DAYS)
    add(session, "later", 1)
    add(session, "late", 10)
    add(session, "old", 50)
    assert [r["baby_name"] for r in api.get(RECORDS).json()] == ["late", "later", "old", "finished"]


def test_only_her_babies_and_only_her_visits_count(api, session) -> None:
    mine = add(session, "mine", 20, saved=ALL_DAYS[:-1])
    add(session, "theirs", 3, asha_id=2)
    session.add(Visit(household_id=mine, visit_day=42, status="saved", asha_id=2))  # not hers
    session.commit()
    assert list(records(api)) == ["mine"]
    assert records(api)["mine"]["status"] == "pending"
    other_asha(session)
    assert list(records(api)) == ["theirs"]


def test_no_babies_is_an_empty_list(api) -> None:
    assert api.get(RECORDS).json() == []
