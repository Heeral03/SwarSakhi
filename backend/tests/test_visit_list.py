"""P7 step 2: the saved visits of one baby."""

from datetime import timedelta

from sqlmodel import select

from app.models import VisitField
from tests.test_confirm import ai, body, change, client, engine, home, post, session, untouched  # noqa: F401
from tests.conftest import app, current_asha
from app.models import Asha


def listed(client, household_id):
    response = client.get(f"/api/households/{household_id}/visits")
    assert response.status_code == 200, response.text
    return response.json()


def test_no_saved_visits_is_an_empty_list(client, home) -> None:
    assert listed(client, home.id) == []


def test_saved_visits_come_newest_first(client, session, home, body) -> None:
    first = post(client, body).json()["visit_id"]
    second = post(client, body | {"visit_day": 7}).json()["visit_id"]
    rows = listed(client, home.id)
    assert [(r["visit_id"], r["visit_day"]) for r in rows] == [(second, 7), (first, 3)]
    assert all(len(r["saved_on"]) == 10 for r in rows)


def test_it_counts_the_fields_that_needed_review_and_were_resolved(client, session, home, body) -> None:
    # Flagged in this recap: weight (two numbers), temperature and danger signs (missing).
    post(client, body)
    assert listed(client, home.id)[0]["reviews_resolved"] == 3
    marked = {r.field_key for r in session.exec(select(VisitField)) if r.needed_review}
    assert marked == {"baby_weight", "baby_temperature", "baby_danger_signs"}


def test_a_change_to_a_field_with_no_flag_is_not_a_review(client, home, body) -> None:
    post(client, change(body, "cord", source="typed_edit", value="naal sookhi hai"))
    assert listed(client, home.id)[0]["reviews_resolved"] == 3


def test_a_new_warning_she_accepted_counts(client, home, body) -> None:
    post(client, change(body, "baby_temperature", value="37 celsius", number="37", acknowledged=True))
    assert listed(client, home.id)[0]["reviews_resolved"] == 3  # the same field, once


def test_visits_saved_before_this_was_kept_show_no_count(client, session, home, body) -> None:
    post(client, body)
    for row in session.exec(select(VisitField)):
        row.needed_review = None
        session.add(row)
    session.commit()
    assert listed(client, home.id)[0]["reviews_resolved"] is None


def test_another_asha_gets_the_same_404_as_for_no_baby(client, home, body) -> None:
    post(client, body)
    app.dependency_overrides[current_asha] = lambda: Asha(id=2, name="B", village_or_ward="V", pin_hash="x")
    theirs, nobody = client.get(f"/api/households/{home.id}/visits"), client.get("/api/households/999/visits")
    assert theirs.status_code == nobody.status_code == 404 and theirs.json() == nobody.json()
