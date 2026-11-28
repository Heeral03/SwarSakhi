import copy
import json
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DatabaseError
from sqlmodel import Session, SQLModel, create_engine, select
from sqlmodel.pool import StaticPool

from app.db import create_db_and_tables, get_session
from app.main import app
from app.models import AuditLog, FollowUp, Household, Visit, VisitField
from app.routers.households import get_today
from app.services.extraction import extract
from app.services.rules import load_rules
from app.services.scheduling import next_visit
from tests.conftest import TEST_ASHA_ID, sign_in

TODAY = date(2026, 3, 20)
# Invented. Day 3 needs: weight, temperature, feeding, cord, danger signs, bleeding.
RECAP = (
    "Bachcha doodh achhe se pee raha hai. Naal sookhi hai. Vajan 2.8 nahi 3.2 kilo hai. "
    "Maa ko zyada bleeding nahi hai. Aankhen saaf hain."
)
QUOTES = {
    "feeding": ("doodh achhe se pee raha hai", None),
    "cord": ("Naal sookhi hai", None),
    "baby_weight": ("Vajan 2.8 nahi 3.2 kilo", None),
    "mother_bleeding": ("zyada bleeding nahi", "absent"),
    "eyes": ("Aankhen saaf hain", None),
}


@pytest.fixture
def engine():
    db = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    create_db_and_tables(db)
    return db


@pytest.fixture
def session(engine):
    with Session(engine) as db:
        yield db


@pytest.fixture
def home(session) -> Household:
    row = Household(mother_name="Mock Mother", baby_name="Mock Baby", village="V",
                    delivery_type="institutional", birth_date=TODAY - timedelta(days=3),
                    asha_id=TEST_ASHA_ID)
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


@pytest.fixture
def client(session):
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_today] = lambda: TODAY
    sign_in()
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def ai(fake_client):
    """The extraction result the browser would hold, made with the real rules."""
    return extract(RECAP, 3, fake_client(QUOTES), load_rules())


def field_body(ai_field, kind: str) -> dict:
    original = ai_field.model_dump(include={"value", "quote", "polarity", "status", "reason", "warnings"})
    return {
        "id": ai_field.id, "value": ai_field.value,
        "number": ai_field.value if kind == "number" else None,
        "polarity": ai_field.polarity, "source": "ai_verified", "ai": original,
    }


@pytest.fixture
def body(ai, home) -> dict:
    """A confirm request with every flag resolved."""
    kinds = {f["id"]: f["kind"] for f in load_rules()["fields"]}
    fields = {f.id: field_body(f, kinds[f.id]) for f in ai.fields}
    fields["baby_weight"] |= {"source": "typed_edit", "value": "2.8", "number": "2.8"}
    fields["baby_temperature"] |= {"source": "dictated_fix", "value": "98.6 hai", "number": "98.6"}
    fields["baby_danger_signs"] |= {"source": "skipped"}
    return {
        "household_id": home.id, "visit_day": 3, "recap_text": RECAP,
        "fields": list(fields.values()), "skipped": ["baby_danger_signs"],
    }


def change(body: dict, field_id: str, **values) -> dict:
    changed = copy.deepcopy(body)
    next(f for f in changed["fields"] if f["id"] == field_id).update(values)
    changed["skipped"] = [f["id"] for f in changed["fields"] if f["source"] == "skipped"]
    return changed


def post(client, body):
    return client.post("/api/visits/confirm", json=body)


def problems(response) -> set[tuple[str | None, str]]:
    assert response.status_code == 422, response.text
    return {(p["field"], p["problem"]) for p in response.json()["detail"]}


def test_the_fixture_has_the_flags_it_means_to(ai) -> None:
    gaps = {(g.field_key, g.kind) for g in ai.gaps}
    assert gaps == {("baby_weight", "needs_check"), ("baby_temperature", "missing"),
                    ("baby_danger_signs", "missing")}


def test_confirm_saves_visit_fields_follow_up_and_one_audit_row(client, session, home, body) -> None:
    response = post(client, body)
    assert response.status_code == 200, response.text

    expected = next_visit(home.delivery_type, home.birth_date, {3}, TODAY)
    assert response.json() == {
        "visit_id": 1, "next_visit_day": expected.visit_day,
        "next_visit_date": expected.due_date.isoformat(), "next_visit_state": expected.state,
    }
    visit = session.exec(select(Visit)).one()
    assert (visit.status, visit.visit_day, visit.raw_text) == ("saved", 3, RECAP)
    assert visit.saved_at is not None

    rows = {r.field_key: r for r in session.exec(select(VisitField))}
    assert len(rows) == len(load_rules()["fields"])
    weight = rows["baby_weight"]
    assert (weight.value, weight.number, weight.source, weight.status) == ("2.8", "2.8", "typed_edit", "edited")
    assert weight.quote == "Vajan 2.8 nahi 3.2 kilo"
    assert (rows["baby_temperature"].number, rows["baby_temperature"].source) == ("98.6", "dictated_fix")
    assert (rows["baby_danger_signs"].status, rows["baby_danger_signs"].value) == ("missing", None)
    assert (rows["mother_bleeding"].polarity, rows["mother_bleeding"].status) == ("absent", "confirmed")

    follow_up = session.exec(select(FollowUp)).one()
    assert (follow_up.kind, follow_up.due_date, follow_up.done) == ("next_visit", expected.due_date, False)
    assert len(session.exec(select(AuditLog)).all()) == 1


def test_audit_row_holds_the_recap_ai_output_edits_and_versions(client, session, body) -> None:
    post(client, body)
    row = session.exec(select(AuditLog)).one()
    assert (row.event, row.visit_id) == ("visit_confirmed", 1)
    payload = json.loads(row.payload_json)
    assert payload["recap_text"] == RECAP

    weight_ai = next(f for f in payload["ai_output"] if f["id"] == "baby_weight")
    assert (weight_ai["quote"], weight_ai["status"], weight_ai["value"]) == (
        "Vajan 2.8 nahi 3.2 kilo", "verified_exact", "3.2")
    assert "multiple_numbers" in weight_ai["warnings"]
    assert {g["field_key"] for g in payload["flags"]} == {"baby_weight", "baby_temperature", "baby_danger_signs"}

    edits = {e["field"]: e for e in payload["edits"]}
    assert set(edits) == {"baby_weight", "baby_temperature", "baby_danger_signs"}
    assert edits["baby_weight"] == {
        "field": "baby_weight", "source": "typed_edit",
        "old_value": "3.2", "new_value": "2.8", "old_number": "3.2", "new_number": "2.8",
        "old_polarity": None, "new_polarity": None,
    }
    assert (edits["baby_temperature"]["old_value"], edits["baby_temperature"]["new_value"]) == (None, "98.6 hai")
    assert payload["model"] == "test-model" and payload["ai_source"] == "llm"
    assert len(payload["prompt_version"]) == 64 and len(payload["rules_hash"]) == 64
    assert payload["time"]


def test_mock_results_are_recorded_as_mock(client, session, body) -> None:
    assert post(client, body | {"ai_source": "mock"}).status_code == 200
    payload = json.loads(session.exec(select(AuditLog)).one().payload_json)
    assert (payload["ai_source"], payload["model"]) == ("mock", None)


def untouched(body, field_id):
    original = next(f for f in body["fields"] if f["id"] == field_id)["ai"]
    number = original["value"] if field_id.endswith(("weight", "temperature")) else None
    return change(body, field_id, source="ai_verified", value=original["value"], number=number,
                  polarity=original["polarity"])


def test_unresolved_needs_check_field_is_422_and_nothing_is_saved(client, session, body) -> None:
    assert ("baby_weight", "unresolved_flag") in problems(post(client, untouched(body, "baby_weight")))
    assert session.exec(select(Visit)).all() == []
    assert session.exec(select(AuditLog)).all() == []


def test_empty_required_field_that_is_not_skipped_is_422(client, body) -> None:
    found = problems(post(client, untouched(body, "baby_danger_signs")))
    assert {("baby_danger_signs", "unresolved_flag"), ("baby_danger_signs", "required_missing")} <= found


def test_accepting_cannot_leave_a_required_field_empty(client, body) -> None:
    bad = change(body, "baby_danger_signs", source="accepted_flagged")
    assert ("baby_danger_signs", "required_missing") in problems(post(client, bad))


def test_accepting_a_flag_keeps_the_ai_answer(client, body) -> None:
    accepted = change(untouched(body, "baby_weight"), "baby_weight", source="accepted_flagged")
    assert post(client, accepted).status_code == 200
    changed = change(accepted, "baby_weight", value="9.9", number="9.9")
    assert ("baby_weight", "changed_without_a_fix") in problems(post(client, changed | {"visit_day": 7}))


@pytest.mark.parametrize(
    ("values", "problem"),
    [
        ({"value": "bukhar nahi hai", "number": "98.6"}, "number_not_in_dictated_text"),
        ({"value": "98.6 hai", "number": "99.6"}, "number_not_in_dictated_text"),
        ({"value": "98.6 hai", "number": None}, "number_not_in_dictated_text"),
        ({"value": None, "number": None}, "number_not_in_dictated_text"),
    ],
)
def test_dictated_numbers_are_read_by_code(client, body, values, problem) -> None:
    bad = change(body, "baby_temperature", **values)
    assert ("baby_temperature", problem) in problems(post(client, bad))


def test_dictated_text_with_a_unit_gives_the_number(client, session, body) -> None:
    good = change(body, "baby_temperature", value="९८.६ °F hai", number="98.6")
    assert post(client, good).status_code == 200


def test_changing_a_value_without_a_fix_is_422(client, body) -> None:
    bad = change(body, "cord", value="naal geeli hai")
    assert ("cord", "changed_without_a_fix") in problems(post(client, bad))


def test_new_words_on_a_yes_no_field_need_an_answer(client, body) -> None:
    bad = change(body, "mother_bleeding", source="typed_edit", value="bleeding hai", polarity=None)
    assert ("mother_bleeding", "yes_no_unanswered") in problems(post(client, bad))


def test_a_yes_no_tap_counts_as_an_answer_for_a_missing_field(client, body) -> None:
    good = change(body, "baby_danger_signs", source="dictated_fix", polarity="absent")
    assert post(client, good).status_code == 200


@pytest.mark.parametrize(
    ("field_id", "values"),
    [
        ("cord", {"source": "typed_edit", "polarity": "present"}),
        ("cord", {"source": "typed_edit", "number": "3"}),
    ],
)
def test_answers_that_do_not_fit_the_field_are_422(client, body, field_id, values) -> None:
    assert (field_id, "answer_does_not_fit_field") in problems(post(client, change(body, field_id, **values)))


@pytest.mark.parametrize("field_id", ["cord", "referral_noted", "baby_weight"])
def test_skip_is_only_for_a_missing_required_field(client, body, field_id) -> None:
    bad = change(body, field_id, source="skipped", value=None, number=None, polarity=None)
    assert (field_id, "cannot_skip") in problems(post(client, bad))


def test_skipped_list_must_match_the_fields(client, body) -> None:
    assert (None, "skipped_list_does_not_match") in problems(post(client, body | {"skipped": []}))


# --- the server does not trust the flags or values sent to it ---


def test_dropping_the_warnings_does_not_remove_the_flag(client, body) -> None:
    bad = untouched(body, "baby_weight")
    next(f for f in bad["fields"] if f["id"] == "baby_weight")["ai"]["warnings"] = []
    assert ("baby_weight", "unresolved_flag") in problems(post(client, bad))


@pytest.mark.parametrize(
    "ai_change",
    [
        {"value": "9.9"},
        {"quote": "this was never said", "value": "this was never said"},
        {"status": "empty"},
    ],
)
def test_ai_output_that_does_not_match_the_recap_is_422(client, body, ai_change) -> None:
    bad = copy.deepcopy(body)
    next(f for f in bad["fields"] if f["id"] == "cord")["ai"].update(ai_change)
    assert ("cord", "ai_output_does_not_match_recap") in problems(post(client, bad))


def test_a_changed_recap_is_422(client, body) -> None:
    bad = body | {"recap_text": RECAP.replace("sookhi", "geeli")}
    assert ("cord", "ai_output_does_not_match_recap") in problems(post(client, bad))


def test_a_cleared_field_needs_a_fix(client, body) -> None:
    bad = copy.deepcopy(body)
    next(f for f in bad["fields"] if f["id"] == "referral_noted")["ai"].update(
        status="cleared", reason="quote_not_found")
    assert ("referral_noted", "unresolved_flag") in problems(post(client, bad))
    assert post(client, change(bad, "referral_noted", source="accepted_flagged")).status_code == 200


@pytest.mark.parametrize("mutate", [lambda f: f[1:], lambda f: [*f, f[0]]], ids=["missing", "repeated"])
def test_every_form_field_must_be_sent_once(client, body, mutate) -> None:
    bad = body | {"fields": mutate(body["fields"])}
    assert (None, "fields_do_not_match_the_form") in problems(post(client, bad))


def test_unknown_household_wrong_day_and_second_save(client, body) -> None:
    assert post(client, body | {"household_id": 99}).status_code == 404
    assert post(client, body | {"visit_day": 1}).status_code == 422  # not an institutional day
    assert post(client, body).status_code == 200
    assert post(client, body).status_code == 409


def test_the_database_refuses_a_second_saved_visit(client, session, body) -> None:
    post(client, body)
    session.add(Visit(household_id=body["household_id"], visit_day=3, status="saved"))
    with pytest.raises(DatabaseError):
        session.commit()


def test_only_the_latest_follow_up_stays_open(client, session, home, fake_client, body) -> None:
    post(client, body)
    second = copy.deepcopy(body) | {"visit_day": 7}
    assert post(client, second).status_code == 200
    rows = session.exec(select(FollowUp).order_by(FollowUp.id)).all()
    assert [r.done for r in rows] == [True, False]


def test_get_saved_visit(client, home, body) -> None:
    post(client, body)
    response = client.get("/api/visits/1")
    assert response.status_code == 200
    saved = response.json()
    assert (saved["baby_name"], saved["visit_day"], saved["recap_text"]) == ("Mock Baby", 3, RECAP)
    assert saved["next_visit_day"] == 7
    weight = next(f for f in saved["fields"] if f["id"] == "baby_weight")
    assert (weight["number"], weight["unit"], weight["source"]) == ("2.8", "kg", "typed_edit")
    assert len(saved["fields"]) == len(load_rules()["fields"])
    assert client.get("/api/visits/99").status_code == 404


# --- the audit log is append only ---


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE auditlog SET payload_json = '{}'",
        "DELETE FROM auditlog",
        "INSERT OR REPLACE INTO auditlog (id, event, payload_json, created_at) VALUES (1, 'x', '{}', '2026-01-01')",
    ],
    ids=["update", "delete", "replace"],
)
def test_raw_sql_cannot_change_an_audit_row(client, session, body, statement) -> None:
    post(client, body)
    before = session.exec(select(AuditLog)).one().payload_json
    with pytest.raises(DatabaseError, match="append only"):
        session.exec(text(statement))
    session.rollback()
    assert session.exec(select(AuditLog)).one().payload_json == before


@pytest.mark.parametrize("action", ["edit", "delete"])
def test_the_orm_cannot_change_an_audit_row(client, session, body, action) -> None:
    post(client, body)
    row = session.exec(select(AuditLog)).one()
    if action == "edit":
        row.event = "changed"
        session.add(row)
    else:
        session.delete(row)
    with pytest.raises(DatabaseError, match="append only"):
        session.commit()


def test_no_route_can_update_or_delete_anything() -> None:
    methods = {m for operations in app.openapi()["paths"].values() for m in operations}
    assert methods <= {"get", "post"}
    assert not any("audit" in path for path in app.openapi()["paths"])


def test_only_the_audit_service_uses_the_audit_table() -> None:
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "app"
    users = {p.relative_to(root).as_posix() for p in root.rglob("*.py") if "AuditLog" in p.read_text()}
    assert users == {"models.py", "services/audit.py"}


# --- old databases get the new columns, keeping their rows ---


def test_old_database_gets_new_columns_without_losing_rows() -> None:
    db = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    with db.begin() as connection:
        connection.execute(text(
            "CREATE TABLE visitfield (id INTEGER PRIMARY KEY, visit_id INTEGER NOT NULL, "
            "field_key VARCHAR NOT NULL, value VARCHAR, quote VARCHAR, status VARCHAR NOT NULL)"))
        connection.execute(text("INSERT INTO visitfield VALUES (1, 1, 'cord', 'v', 'q', 'confirmed')"))
    create_db_and_tables(db)
    create_db_and_tables(db)  # safe to run again
    with Session(db) as session:
        row = session.exec(select(VisitField)).one()
    assert (row.value, row.number, row.polarity, row.source) == ("v", None, None, None)


# --- P6: the number checks run again on confirm ---


def test_a_dictated_number_that_trips_a_check_must_be_acknowledged(client, session, body) -> None:
    bad = change(body, "baby_temperature", value="37 celsius", number="37")
    assert ("baby_temperature", "number_needs_check") in problems(post(client, bad))
    assert session.exec(select(Visit)).all() == []

    good = change(bad, "baby_temperature", acknowledged=True)
    assert post(client, good).status_code == 200
    row = next(r for r in session.exec(select(VisitField)) if r.field_key == "baby_temperature")
    assert (row.number, row.accepted_flag) == ("37", True)  # never converted
    edit = next(e for e in json.loads(session.exec(select(AuditLog)).one().payload_json)["edits"]
                if e["field"] == "baby_temperature")
    assert edit["fix_warnings"] == ["unit_mismatch", "number_out_of_range"]
    assert edit["acknowledged"] is True


def test_a_picked_number_is_checked_too(client, body) -> None:
    bad = change(body, "baby_weight", value="2800", number="2800")
    assert ("baby_weight", "number_needs_check") in problems(post(client, bad))


@pytest.mark.parametrize(
    ("quote", "number"),
    [("Vajan 2800 gram hai", "2800"), ("Vajan 37 gram hai", "37")],
)
def test_an_ai_number_with_a_wrong_unit_cannot_stay_unresolved(client, home, fake_client, body, quote, number) -> None:
    recap = RECAP.replace("Vajan 2.8 nahi 3.2 kilo hai", quote)
    result = extract(recap, 3, fake_client(QUOTES | {"baby_weight": (quote, None)}), load_rules())
    weight = next(f for f in result.fields if f.id == "baby_weight")
    assert weight.warnings == ["unit_mismatch", "number_out_of_range"]

    new = copy.deepcopy(body) | {"recap_text": recap}
    new["fields"] = [field_body(weight, "number") if f["id"] == "baby_weight" else f for f in new["fields"]]
    next(f for f in new["fields"] if f["id"] == "baby_weight")["ai"]["warnings"] = []  # hidden by the browser
    assert ("baby_weight", "unresolved_flag") in problems(post(client, new))


# --- P6: Saved shows the visit after the one saved; Home still shows what is overdue ---


def test_next_visit_is_after_the_saved_day_while_home_keeps_the_missed_one(client, session, home, body) -> None:
    home.birth_date = TODAY - timedelta(days=10)  # days 3 and 7 are past, day 3 is never saved
    session.add(home)
    session.commit()

    response = post(client, body | {"visit_day": 7})
    assert response.status_code == 200, response.text
    due = (home.birth_date + timedelta(days=14)).isoformat()
    assert (response.json()["next_visit_day"], response.json()["next_visit_date"]) == (14, due)

    saved = client.get("/api/visits/1").json()
    assert (saved["next_visit_day"], saved["next_visit_date"]) == (14, due)
    first = client.get("/api/visits/1/output").json()["follow_ups"][0]
    assert (first["kind"], first["visit_day"], first["due_date"]) == ("next_visit", 14, due)
    follow_up = session.exec(select(FollowUp)).one()
    assert (follow_up.due_date.isoformat(), follow_up.note) == (due, "visit day 14")

    row = client.get("/api/households").json()[0]
    assert (row["next_visit_day"], row["due_state"]) == (3, "overdue")


def test_after_the_last_visit_day_there_is_no_next_visit(client, session, body) -> None:
    response = post(client, body | {"visit_day": 42})
    assert response.status_code == 200, response.text
    assert response.json()["next_visit_day"] is None and response.json()["next_visit_date"] is None
    assert session.exec(select(FollowUp)).all() == []
    assert all(i["kind"] != "next_visit" for i in client.get("/api/visits/1/output").json()["follow_ups"])
    assert client.get("/api/households").json()[0]["next_visit_day"] == 3  # still listed as missed


@pytest.mark.parametrize(("source", "mock"), [("llm", False), ("mock", True)])
def test_a_visit_from_a_canned_result_is_marked_mock(client, session, body, source, mock) -> None:
    assert post(client, body | {"ai_source": source}).status_code == 200
    assert session.exec(select(Visit)).one().is_mock is mock


def test_a_saved_visit_carries_the_hindi_field_names(client, body) -> None:
    post(client, body)
    fields = {f["id"]: f for f in client.get("/api/visits/1").json()["fields"]}
    labels = {f["id"]: f["label_hi"] for f in load_rules()["fields"]}
    assert {key: f["label_hi"] for key, f in fields.items()} == labels
