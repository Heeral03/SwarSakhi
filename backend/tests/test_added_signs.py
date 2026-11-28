"""P3F part B: danger signs added by the ASHA are rechecked, saved and audited."""

import json

import pytest
from sqlalchemy import text
from sqlmodel import Session, create_engine, select
from sqlmodel.pool import StaticPool

from app.db import create_db_and_tables
from app.models import AuditLog, Visit, VisitField
from tests.test_confirm import ai, body, change, client, engine, home, post, problems, session  # noqa: F401

DANGER = "baby_danger_signs"
ONE, TWO = "Saans tez chal rahi hai", "sust sa hai"


def with_signs(body, signs, **values) -> dict:
    """The danger-sign field answered "present" with her own signs."""
    answer = {"source": "dictated_fix", "polarity": "present", "added_signs": signs} | values
    return change(body, DANGER, **answer)


def event(action, said, index, time="2026-03-20T09:00:00.000Z") -> dict:
    return {"action": action, "text": said, "index": index, "time": time}


def danger_row(session) -> VisitField:
    return next(r for r in session.exec(select(VisitField)) if r.field_key == DANGER)


def audit_rows(session, prefix="danger_sign_") -> list[tuple[str, dict]]:
    rows = session.exec(select(AuditLog).order_by(AuditLog.id))
    return [(r.event, json.loads(r.payload_json)) for r in rows if r.event.startswith(prefix)]


def test_added_signs_are_saved_with_the_visit_in_order(client, session, body) -> None:
    response = post(client, with_signs(body, [f"  {ONE}  ", "sust \n sa   hai"]))
    assert response.status_code == 200, response.text

    row = danger_row(session)
    assert json.loads(row.added_signs) == [ONE, TWO]  # trimmed, one line each
    assert (row.polarity, row.source, row.status, row.value) == ("present", "dictated_fix", "edited", None)
    saved = client.get("/api/visits/1").json()
    assert next(f for f in saved["fields"] if f["id"] == DANGER)["added_signs"] == [ONE, TWO]
    assert all(f["added_signs"] == [] for f in saved["fields"] if f["id"] != DANGER)
    assert all(r.added_signs is None for r in session.exec(select(VisitField)) if r.field_key != DANGER)


def test_signs_are_not_checked_against_the_recap_and_no_number_is_read(client, session, body) -> None:
    said = "saans 70 baar, yeh recap mein nahi tha"
    assert post(client, with_signs(body, [said])).status_code == 200
    row = danger_row(session)
    assert json.loads(row.added_signs) == [said] and row.number is None


@pytest.mark.parametrize("signs", [[""], ["   "], ["\n"], ["क" * 121], [ONE, ""]])
def test_an_empty_or_too_long_sign_is_422_and_nothing_is_saved(client, session, body, signs) -> None:
    assert (DANGER, "added_sign_invalid") in problems(post(client, with_signs(body, signs)))
    assert session.exec(select(Visit)).all() == session.exec(select(AuditLog)).all() == []


def test_120_characters_after_trimming_is_allowed(client, body) -> None:
    assert post(client, with_signs(body, [f"   {'क' * 120}   "])).status_code == 200


@pytest.mark.parametrize("bad", ["Saans tez", [3], [None], [["x"]], [True]])
def test_signs_that_are_not_a_list_of_strings_are_422(client, session, body, bad) -> None:
    assert post(client, with_signs(body, bad)).status_code == 422
    assert session.exec(select(Visit)).all() == []


def test_a_very_long_list_is_422(client, body) -> None:
    assert post(client, with_signs(body, [f"sign {n}" for n in range(51)])).status_code == 422


@pytest.mark.parametrize("field_id", ["cord", "mother_bleeding", "baby_weight", "referral_noted"])
@pytest.mark.parametrize("extra", [{"added_signs": [ONE]}, {"added_signs": []}, {"sign_events": []}])
def test_other_fields_may_not_send_signs(client, session, body, field_id, extra) -> None:
    bad = change(body, field_id, **extra)
    assert (field_id, "added_signs_not_allowed") in problems(post(client, bad))
    assert session.exec(select(Visit)).all() == []


def test_no_with_an_added_sign_is_refused(client, session, body) -> None:
    found = problems(post(client, with_signs(body, [ONE], polarity="absent")))
    assert (DANGER, "added_signs_conflict_with_absent") in found
    assert session.exec(select(Visit)).all() == session.exec(select(AuditLog)).all() == []


@pytest.mark.parametrize(
    "values",
    [
        {"polarity": None},
        {"source": "skipped", "polarity": None},
        {"source": "ai_verified", "polarity": None},
        {"source": "accepted_flagged"},
    ],
)
def test_with_an_added_sign_she_must_have_tapped_yes(client, session, body, values) -> None:
    found = problems(post(client, with_signs(body, [ONE], **values)))
    assert (DANGER, "added_signs_need_a_yes_tap") in found
    assert session.exec(select(Visit)).all() == []


def test_the_ai_saying_no_does_not_get_around_the_rule(client, body) -> None:
    # Leaving the field as the AI had it still counts as "no" if that is the polarity sent.
    bad = with_signs(body, [ONE], source="ai_verified", polarity="absent")
    assert (DANGER, "added_signs_conflict_with_absent") in problems(post(client, bad))


def test_one_audit_row_for_each_add_and_remove(client, session, body) -> None:
    events = [
        event("added", ONE, 0, "2026-03-20T09:00:01.000Z"),
        event("added", "galat line", 1, "2026-03-20T09:00:02.000Z"),
        event("added", TWO, 2, "2026-03-20T09:00:03.000Z"),
        event("removed", "galat line", 1, "2026-03-20T09:00:04.000Z"),
    ]
    assert post(client, with_signs(body, [ONE, TWO], sign_events=events)).status_code == 200

    rows = audit_rows(session)
    assert [(name, p["text"]) for name, p in rows] == [
        ("danger_sign_added", ONE), ("danger_sign_added", "galat line"),
        ("danger_sign_added", TWO), ("danger_sign_removed", "galat line"),
    ]
    assert [p["time"] for _, p in rows] == [
        f"2026-03-20T09:00:0{n}+00:00" for n in range(1, 5)]
    assert all(p["time_from"] == "phone" and p["field"] == DANGER and p["recorded_at"] for _, p in rows)
    assert all(r.visit_id == 1 for r in session.exec(select(AuditLog)))
    (confirmed,) = audit_rows(session, "visit_confirmed")
    edit = next(e for e in confirmed[1]["edits"] if e["field"] == DANGER)
    assert edit["added_signs"] == [ONE, TWO]


def test_a_sign_added_and_then_removed_is_still_audited(client, session, body) -> None:
    events = [event("added", ONE, 0), event("removed", ONE, 0)]
    # With no sign left, "no" is allowed again.
    request = with_signs(body, [], sign_events=events, polarity="absent")
    assert post(client, request).status_code == 200, post(client, request).text
    assert [name for name, _ in audit_rows(session)] == ["danger_sign_added", "danger_sign_removed"]
    assert danger_row(session).added_signs is None


def test_without_a_history_each_sign_is_audited_with_the_server_time(client, session, body) -> None:
    assert post(client, with_signs(body, [ONE, TWO])).status_code == 200
    rows = audit_rows(session)
    assert [(name, p["text"]) for name, p in rows] == [("danger_sign_added", ONE), ("danger_sign_added", TWO)]
    assert all(p["time_from"] == "server" and p["time"] == p["recorded_at"] for _, p in rows)


@pytest.mark.parametrize(
    ("signs", "events"),
    [
        ([ONE], []),
        ([], [event("added", ONE, 0)]),
        ([ONE], [event("added", TWO, 0)]),
        ([ONE], [event("added", ONE, 3)]),
        ([ONE], [event("added", ONE, 0), event("removed", TWO, 0)]),
        ([ONE], [event("added", ONE, 0), event("removed", ONE, 4)]),
        ([ONE], [event("added", ONE, 0), event("removed", ONE, -1)]),
    ],
)
def test_a_history_that_does_not_give_the_list_is_422(client, session, body, signs, events) -> None:
    bad = with_signs(body, signs, sign_events=events)
    assert (DANGER, "sign_history_does_not_match") in problems(post(client, bad))
    assert session.exec(select(AuditLog)).all() == []


def test_a_removed_sign_must_also_have_been_a_valid_one(client, body) -> None:
    long = "x" * 121
    bad = with_signs(body, [], sign_events=[event("added", long, 0), event("removed", long, 0)], polarity="absent")
    assert (DANGER, "added_sign_invalid") in problems(post(client, bad))


def test_sign_audit_rows_cannot_be_changed(client, session, body) -> None:
    from sqlalchemy.exc import DatabaseError

    post(client, with_signs(body, [ONE]))
    with pytest.raises(DatabaseError, match="append only"):
        session.exec(text("DELETE FROM auditlog WHERE event = 'danger_sign_added'"))


def test_an_old_database_gains_the_new_columns() -> None:
    db = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    with db.begin() as connection:
        connection.execute(text(
            "CREATE TABLE visitfield (id INTEGER PRIMARY KEY, visit_id INTEGER NOT NULL, "
            "field_key VARCHAR NOT NULL, value VARCHAR, quote VARCHAR, status VARCHAR NOT NULL)"))
        connection.execute(text("INSERT INTO visitfield VALUES (1, 1, 'cord', 'v', 'q', 'confirmed')"))
    create_db_and_tables(db)
    with Session(db) as session:
        row = session.exec(select(VisitField)).one()
    assert (row.value, row.added_signs) == ("v", None)
