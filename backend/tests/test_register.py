"""P8 step 3: registering a baby, its schedule, and the limited edits."""

import json
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, create_engine, select
from sqlmodel.pool import StaticPool

from app.db import create_db_and_tables, get_session
from app.main import app
from app.models import Asha, AuditLog, FollowUp, Household, Visit
from app.routers.households import get_now, get_today
from app.services.rules import load_rules
from app.services.scheduling import due_visits
from tests.conftest import TEST_ASHA_ID, sign_in
from app.routers.deps import current_asha

TODAY = date(2026, 3, 20)
NOW = datetime(2026, 3, 20, 10, 0, tzinfo=timezone.utc)
URL = "/api/households"


class Clock:
    now = NOW


@pytest.fixture
def clock():
    fake = Clock()
    return fake


@pytest.fixture
def session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    create_db_and_tables(engine)
    with Session(engine) as db:
        db.add(Asha(id=TEST_ASHA_ID, name="Test ASHA", village_or_ward="मानपुरा", pin_hash="unused"))
        db.add(Asha(id=2, name="Other ASHA", village_or_ward="Other", pin_hash="unused"))
        db.commit()
        yield db


@pytest.fixture
def api(session, clock):
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_today] = lambda: TODAY
    app.dependency_overrides[get_now] = lambda: clock.now
    sign_in()
    app.dependency_overrides[current_asha] = lambda: session.get(Asha, TEST_ASHA_ID)
    yield TestClient(app)
    app.dependency_overrides.clear()


def other_asha(session) -> None:
    app.dependency_overrides[current_asha] = lambda: session.get(Asha, 2)


def baby(days_old: int = 3, **values) -> dict:
    return {
        "mother_name": "मीरा", "birth_date": (TODAY - timedelta(days=days_old)).isoformat(),
        "delivery_place": "institution",
    } | values


def register(api, days_old: int = 3, **values) -> dict:
    response = api.post(URL, json=baby(days_old, **values))
    assert response.status_code == 201, response.text
    return response.json()


def problems(response) -> set[tuple[str | None, str]]:
    assert response.status_code == 422, response.text
    return {(p["field"], p["problem"]) for p in response.json()["detail"]}


def audit_rows(session) -> list[tuple[str, int, int, dict]]:
    rows = session.exec(select(AuditLog).order_by(AuditLog.id))
    return [(r.event, r.asha_id, r.household_id, json.loads(r.payload_json)) for r in rows]


# --- registering ---


def test_only_the_required_fields_are_needed(api, session) -> None:
    made = register(api)
    assert made == {
        "id": made["id"], "mother_name": "मीरा", "baby_name": "", "baby_sex": "not_told",
        "birth_date": "2026-03-17", "delivery_place": "institution", "village": "मानपुरा",
        "family_note": "", "twin_order": None, "age_days": 3, "hbnc_closed": False, "can_correct": True,
        "visits": made["visits"], "mother_id": made["mother_id"],
        "display_name": "", "mother_display_name": "मीरा", "display_village": "मानपुरा",
    }
    row = session.get(Household, made["id"])
    assert (row.asha_id, row.delivery_type, row.hbnc_closed) == (TEST_ASHA_ID, "institutional", False)


def test_names_are_stored_as_dictated(api, session) -> None:
    said = {"mother_name": "  मीरा देवी।  ", "baby_name": " Chhoटू ", "village": " रामपुर (उत्तर) ",
            "family_note": " घर नीले दरवाज़े वाला ", "baby_sex": "girl"}
    row = session.get(Household, register(api, **said)["id"])
    # Only the outer spaces go. Spelling, script and punctuation stay.
    assert (row.mother_name, row.baby_name, row.village, row.family_note, row.baby_sex) == (
        "मीरा देवी।", "Chhoटू", "रामपुर (उत्तर)", "घर नीले दरवाज़े वाला", "girl")


@pytest.mark.parametrize(("place", "days"), [("home", "home"), ("institution", "institutional")])
def test_the_schedule_comes_from_the_scheduling_rule(api, place, days) -> None:
    made = register(api, days_old=0, delivery_place=place)
    expected = due_visits(days, TODAY, set(), TODAY, load_rules())
    assert made["visits"] == [v.model_dump(mode="json") for v in expected]
    assert (made["visits"][0]["visit_day"] == 1) == (place == "home")  # day 1 for home births only


def test_a_new_baby_is_on_her_list(api) -> None:
    made = register(api)
    (row,) = api.get(URL).json()
    assert (row["id"], row["next_visit_day"], row["due_state"]) == (made["id"], 3, "due")
    assert api.get(f"{URL}/{made['id']}").json() == made


@pytest.mark.parametrize(
    ("values", "problem"),
    [
        ({"mother_name": ""}, ("mother_name", "required")),
        ({"mother_name": "   "}, ("mother_name", "required")),
        ({"mother_name": "म" * 81}, ("mother_name", "too_long")),
        ({"baby_name": "a" * 81}, ("baby_name", "too_long")),
        ({"village": "v" * 81}, ("village", "too_long")),
        ({"family_note": "n" * 201}, ("family_note", "too_long")),
        ({"family_note": "phone 98765 43210"}, ("family_note", "has_long_number")),
        ({"family_note": "आधार १२३४-५६७८-९९९९"}, ("family_note", "has_long_number")),
        ({"mother_name": "मीरा 9876543210"}, ("mother_name", "has_long_number")),
        ({"birth_date": (TODAY + timedelta(days=1)).isoformat()}, ("birth_date", "in_future")),
        ({"birth_date": (TODAY - timedelta(days=61)).isoformat()}, ("birth_date", "too_old")),
    ],
)
def test_invalid_values_are_422_and_nothing_is_saved(api, session, values, problem) -> None:
    assert problem in problems(api.post(URL, json=baby() | values))
    assert session.exec(select(Household)).all() == session.exec(select(AuditLog)).all() == []


@pytest.mark.parametrize("note", ["28-11-2026 को आना", "घर 12, गली 4", "पिन 303001"])
def test_dates_and_short_numbers_are_allowed(api, note) -> None:
    register(api, family_note=note)


@pytest.mark.parametrize("missing", ["birth_date", "delivery_place", "mother_name"])
def test_missing_required_fields_are_422(api, missing) -> None:
    body = baby()
    del body[missing]
    assert api.post(URL, json=body).status_code == 422


@pytest.mark.parametrize("extra", [{"aadhaar": "1"}, {"phone": "1"}, {"caste": "x"}, {"asha_id": 2}])
def test_fields_we_do_not_collect_are_refused(api, session, extra) -> None:
    assert api.post(URL, json=baby() | extra).status_code == 422
    assert session.exec(select(Household)).all() == []


@pytest.mark.parametrize("bad", [{"delivery_place": "road"}, {"baby_sex": "x"}, {"birth_date": "28/11/2026"}])
def test_bad_choices_are_422(api, bad) -> None:
    assert api.post(URL, json=baby() | bad).status_code == 422


@pytest.mark.parametrize(("days_old", "closed"), [(42, False), (43, True), (60, True)])
def test_after_42_days_it_saves_but_makes_no_visits(api, days_old, closed) -> None:
    made = register(api, days_old=days_old)
    assert made["hbnc_closed"] is closed
    assert (made["visits"] == []) is closed
    assert (api.get(URL).json() == []) is closed  # nothing to do for her today


def test_no_visit_can_be_confirmed_for_a_closed_baby(api, session) -> None:
    made = register(api, days_old=50)
    body = {"household_id": made["id"], "visit_day": 42, "recap_text": "x", "fields": []}
    response = api.post("/api/visits/confirm", json=body)
    assert response.status_code == 422 and response.json()["detail"][0]["problem"] == "not_a_visit_day"


def test_a_baby_who_turns_43_days_later_keeps_the_schedule(api) -> None:
    made = register(api, days_old=42)
    app.dependency_overrides[get_today] = lambda: TODAY + timedelta(days=5)
    assert api.get(f"{URL}/{made['id']}").json()["visits"] != []


# --- duplicates ---


@pytest.mark.parametrize("again", ["मीरा", " मीरा ", "मीरा।", "मीरा ."])
def test_the_same_mother_and_birth_date_is_a_duplicate(api, session, again) -> None:
    first = register(api)
    response = api.post(URL, json=baby() | {"mother_name": again, "delivery_place": "home"})
    assert response.status_code == 409
    assert response.json()["detail"] == {"problem": "duplicate_baby", "household_id": first["id"]}
    assert len(session.exec(select(Household)).all()) == 1


def test_latin_names_match_without_case_or_extra_spaces(api) -> None:
    register(api, mother_name="Meera  Devi")
    assert api.post(URL, json=baby() | {"mother_name": "meera devi."}).status_code == 409


def test_another_date_mother_or_asha_is_not_a_duplicate(api, session) -> None:
    register(api)
    register(api, days_old=4, new_mother=True)
    register(api, mother_name="गीता")
    other_asha(session)
    register(api)


# --- ownership ---


def test_another_asha_cannot_read_edit_or_correct(api, session) -> None:
    made = register(api)
    before = session.get(Household, made["id"]).model_dump()
    other_asha(session)
    for url, body in (("", None), ("/edit", {"baby_name": "x"}), ("/correct", {"delivery_place": "home"})):
        call = (lambda i: api.get(f"{URL}/{i}{url}")) if body is None else (lambda i: api.post(f"{URL}/{i}{url}", json=body))
        theirs, nobody = call(made["id"]), call(9999)
        assert theirs.status_code == nobody.status_code == 404 and theirs.json() == nobody.json()
    session.expire_all()
    assert session.get(Household, made["id"]).model_dump() == before
    assert len(audit_rows(session)) == 1
    assert api.get(URL).json() == []


# --- audit ---


def test_registration_is_audited(api, session) -> None:
    made = register(api, baby_name="गुड़िया", baby_sex="girl")
    ((event, asha_id, household_id, payload),) = audit_rows(session)
    assert (event, asha_id, household_id) == ("baby_registered", TEST_ASHA_ID, made["id"])
    assert payload["baby"] == {
        "mother_name": "मीरा", "baby_name": "गुड़िया", "baby_sex": "girl", "birth_date": "2026-03-17",
        "delivery_place": "institution", "village": "मानपुरा", "family_note": "", "twin_order": None,
    }
    assert payload["time"] == NOW.isoformat()


# --- the limited edit ---


def edit(api, made, **values):
    return api.post(f"{URL}/{made['id']}/edit", json=values)


def test_name_note_and_village_can_change_and_each_change_is_audited(api, session) -> None:
    made = register(api, baby_name="गुड़िया")
    response = edit(api, made, baby_name="", family_note="नया नोट", village="रामगढ़")
    assert response.status_code == 200
    assert (response.json()["baby_name"], response.json()["family_note"], response.json()["village"]) == (
        "", "नया नोट", "रामगढ़")
    event, asha_id, household_id, payload = audit_rows(session)[-1]
    assert (event, asha_id, household_id) == ("baby_edited", TEST_ASHA_ID, made["id"])
    assert payload["changes"] == {
        "baby_name": {"old": "गुड़िया", "new": ""},
        "family_note": {"old": "", "new": "नया नोट"},
        "village": {"old": "मानपुरा", "new": "रामगढ़"},
    }


def test_an_edit_that_changes_nothing_writes_nothing(api, session) -> None:
    made = register(api)
    assert edit(api, made, village="मानपुरा").status_code == 200
    assert edit(api, made).status_code == 200
    assert len(audit_rows(session)) == 1


@pytest.mark.parametrize("locked", ["mother_name", "baby_sex", "birth_date", "delivery_place", "asha_id"])
def test_everything_else_is_read_only(api, session, locked) -> None:
    made = register(api)
    assert edit(api, made, **{locked: "home"}).status_code == 422
    assert len(audit_rows(session)) == 1


@pytest.mark.parametrize(
    ("values", "problem"),
    [
        ({"village": "  "}, ("village", "required")),
        ({"family_note": "n" * 201}, ("family_note", "too_long")),
        ({"family_note": "9876543210"}, ("family_note", "has_long_number")),
    ],
)
def test_edits_are_checked_too(api, values, problem) -> None:
    assert problem in problems(edit(api, register(api), **values))


# --- one correction of birth date or delivery place within 24 hours ---


def correct(api, made, **values):
    return api.post(f"{URL}/{made['id']}/correct", json=values)


def test_a_correction_changes_the_schedule_and_keeps_the_old_values(api, session, clock) -> None:
    made = register(api)
    clock.now = NOW + timedelta(hours=24)
    response = correct(api, made, birth_date="2026-03-19", delivery_place="home")
    assert response.status_code == 200, response.text
    new = response.json()
    assert (new["birth_date"], new["delivery_place"], new["can_correct"]) == ("2026-03-19", "home", False)
    assert [v["visit_day"] for v in new["visits"]] == load_rules()["visit_days"]["home"]
    assert new["visits"][0]["due_date"] == "2026-03-20"
    event, asha_id, _, payload = audit_rows(session)[-1]
    assert (event, asha_id) == ("baby_corrected", TEST_ASHA_ID)
    assert payload["changes"] == {
        "birth_date": {"old": "2026-03-17", "new": "2026-03-19"},
        "delivery_place": {"old": "institution", "new": "home"},
    }


def test_only_one_correction(api) -> None:
    made = register(api)
    assert correct(api, made, delivery_place="home").status_code == 200
    again = correct(api, made, delivery_place="institution")
    assert again.status_code == 409 and again.json()["detail"]["problem"] == "already_corrected"


def test_not_after_24_hours(api, clock, session) -> None:
    made = register(api)
    clock.now = NOW + timedelta(hours=24, seconds=1)
    assert api.get(f"{URL}/{made['id']}").json()["can_correct"] is False
    response = correct(api, made, delivery_place="home")
    assert response.status_code == 409 and response.json()["detail"]["problem"] == "correction_window_closed"
    assert len(audit_rows(session)) == 1


def test_not_for_a_baby_seeded_without_a_registration_time(api, session) -> None:
    row = Household(mother_name="M", baby_name="B", village="V", delivery_type="home", birth_date=TODAY,
                    asha_id=TEST_ASHA_ID)
    session.add(row)
    session.commit()
    detail = api.get(f"{URL}/{row.id}").json()
    assert (detail["can_correct"], detail["baby_sex"], detail["family_note"], detail["hbnc_closed"]) == (
        False, "not_told", "", False)
    assert correct(api, {"id": row.id}, delivery_place="institution").status_code == 409


def test_not_once_a_visit_is_saved(api, session) -> None:
    made = register(api)
    session.add(Visit(household_id=made["id"], visit_day=3, status="saved", asha_id=TEST_ASHA_ID))
    session.commit()
    assert api.get(f"{URL}/{made['id']}").json()["can_correct"] is False
    response = correct(api, made, delivery_place="home")
    assert response.status_code == 409 and response.json()["detail"]["problem"] == "visit_already_saved"


@pytest.mark.parametrize(
    ("values", "problem"),
    [
        ({}, (None, "nothing_to_correct")),
        ({"birth_date": "2026-03-17", "delivery_place": "institution"}, (None, "nothing_to_correct")),
        ({"birth_date": "2026-03-21"}, ("birth_date", "in_future")),
        ({"birth_date": "2026-01-01"}, ("birth_date", "too_old")),
    ],
)
def test_a_correction_is_checked_and_a_refused_one_is_not_used_up(api, values, problem) -> None:
    made = register(api)
    assert problem in problems(correct(api, made, **values))
    assert api.get(f"{URL}/{made['id']}").json()["can_correct"] is True


def test_a_correction_cannot_make_a_duplicate(api) -> None:
    first = register(api)
    second = register(api, days_old=4, new_mother=True)
    response = correct(api, second, birth_date=first["birth_date"])
    assert response.status_code == 409
    assert response.json()["detail"] == {"problem": "duplicate_baby", "household_id": first["id"]}


def test_a_correction_past_42_days_closes_the_visits(api) -> None:
    made = register(api, days_old=42)
    new = correct(api, made, birth_date=(TODAY - timedelta(days=43)).isoformat()).json()
    assert (new["hbnc_closed"], new["visits"]) == (True, [])


def test_two_identical_requests_at_once_make_one_baby(tmp_path) -> None:
    from concurrent.futures import ThreadPoolExecutor

    engine = create_engine(f"sqlite:///{tmp_path / 'race.db'}", connect_args={"check_same_thread": False})
    create_db_and_tables(engine)
    with Session(engine) as db:
        db.add(Asha(id=TEST_ASHA_ID, name="A", village_or_ward="V", pin_hash="unused"))
        db.commit()

    def fresh():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_session] = fresh
    app.dependency_overrides[get_today] = lambda: TODAY
    sign_in()
    try:
        with ThreadPoolExecutor(8) as pool:
            codes = sorted(pool.map(lambda _: TestClient(app).post(URL, json=baby()).status_code, range(8)))
    finally:
        app.dependency_overrides.clear()
    assert codes == [201] + [409] * 7
