"""P13 part D: form questions the ASHA answers herself. Kept apart from the AI-extracted
fields, audited, scoped, no model. Invented data."""

import json

import pytest
from fastapi.testclient import TestClient
from sqlmodel import select

from app.config import get_settings
from app.db import get_session
from app.main import app
from app.models import AuditLog, Visit, VisitField
from tests.conftest import TEST_ASHA_ID
from tests.test_visit_records import FULL, baby, client, dump, said, session, visit  # noqa: F401

DEMO = ["a_meals", "a_pads", "a_crying", "c_pustules", "c_jaundice"]
REST = [
    "a_warm", "b_discharge", "b_speech_fits", "b_milk", "b_breast", "c_skin_fold", "d_limp", "d_feeding_less",
    "d_cry_weak", "d_abdomen_vomit", "d_cold_or_fever", "d_chest_indrawing", "d_umbilicus_pus", "action_taken",
]
MISMATCH = "आपने खतरे के निशान 'नहीं' चुना था, पर यहाँ 'हाँ' है। जाँचो।"
NO_SIGN = {"baby_danger_signs": said("कोई खतरा नहीं", polarity="absent")}


def a_visit(session, fields=FULL, **more) -> Visit:
    return visit(session, baby(session, **more), fields=fields)


def answer(client, row, key, value, expect=200):
    response = client.post(f"/api/visits/{row.id}/form-answers", json={"key": key, "value": value})
    assert response.status_code == expect, response.text
    return response.json()


def view(client, row, lang="hi") -> dict:
    return client.get(f"/api/visits/{row.id}/records?lang={lang}").json()


def stored(session, row) -> dict:
    session.refresh(row)
    return {entry["key"]: entry for entry in json.loads(row.form_answers or "[]")}


def audit_rows(session):
    return [(r.event, json.loads(r.payload_json), r.asha_id, r.household_id, r.visit_id)
            for r in session.exec(select(AuditLog).order_by(AuditLog.id))]


# --- saving and clearing ---


def test_an_answer_is_stored_as_hers_with_the_time(client, session) -> None:
    row = a_visit(session)
    assert answer(client, row, "a_meals", "3") == {"key": "a_meals", "value": "3", "warnings": []}
    entry = stored(session, row)["a_meals"]
    assert (entry["value"], entry["unit"], entry["by"]) == ("3", "meals", "asha")
    assert entry["time"].startswith("20")


@pytest.mark.parametrize("key, value, kept", [
    ("a_crying", "yes", "yes"), ("a_crying", "no", "no"), ("a_warm", "na", "na"),
    ("a_meals", " ३ ", "3"), ("a_pads", "2.5", "2.5"),
    ("action_taken", "  अस्पताल भेजा  ", "अस्पताल भेजा"), ("extra_note", "- घर पर सब हैं..", "- घर पर सब हैं.."),
])
def test_good_values_are_kept_trimmed_and_otherwise_as_given(client, session, key, value, kept) -> None:
    row = a_visit(session)
    assert answer(client, row, key, value)["value"] == kept
    assert stored(session, row)[key]["value"] == kept


@pytest.mark.parametrize("key, value, problem", [
    ("a_crying", "maybe", "bad_choice"),
    ("a_crying", "na", "bad_choice"),  # only some rows can be "does not apply"
    ("a_meals", "तीन", "not_a_number"),
    ("a_meals", "-1", "not_a_number"),
    ("a_meals", "3 बार", "not_a_number"),
    ("action_taken", "क" * 201, "too_long"),
    ("extra_note", "98765 43210", "has_long_number"),
    ("no_such_key", "yes", "unknown_key"),
    ("a_feeding", "yes", "unknown_key"),  # the app holds this from her recap
    ("c_weight", "3.2", "unknown_key"),
    ("baby_weight", "3.2", "unknown_key"),
])
def test_bad_values_and_keys_are_refused_and_nothing_is_written(client, session, key, value, problem) -> None:
    row = a_visit(session)
    before = dump(session)
    assert answer(client, row, key, value, expect=422)["detail"] == [{"field": key, "problem": problem}]
    assert dump(session) == before


@pytest.mark.parametrize("body", [
    {"key": "a_meals", "value": 3}, {"value": "3"}, {"key": "a_meals", "value": "3", "by": "ai"},
])
def test_a_body_with_anything_else_is_refused_without_echoing_it(client, session, body) -> None:
    row = a_visit(session)
    response = client.post(f"/api/visits/{row.id}/form-answers", json=body)
    assert response.status_code == 422 and '"input":' not in response.text


def test_an_odd_number_is_saved_and_only_flagged(client, session) -> None:
    row = a_visit(session)
    assert answer(client, row, "a_meals", "40")["warnings"] == ["number_out_of_range"]
    assert stored(session, row)["a_meals"]["value"] == "40"
    assert view(client, row)["checks"] == ["24 घंटे में माँ कितनी बार पूरा खाना खाती है: 40। यह संख्या जाँचो।"]


@pytest.mark.parametrize("nothing", [None, "", "   ", "not_asked"])
def test_not_asked_is_not_stored_and_clears_an_answer(client, session, nothing) -> None:
    row = a_visit(session)
    answer(client, row, "a_crying", "yes")
    assert answer(client, row, "a_crying", nothing)["value"] is None
    session.refresh(row)
    assert row.form_answers is None


# --- the audit log ---


def test_every_set_change_and_clear_is_audited_with_old_and_new(client, session) -> None:
    row = a_visit(session)
    for value in ("yes", "no", None):
        answer(client, row, "a_crying", value)
    rows = audit_rows(session)
    assert [(event, p["key"], p["old"], p["new"], p["by"]) for event, p, *_ in rows] == [
        ("form_answer_set", "a_crying", None, "yes", "asha"),
        ("form_answer_set", "a_crying", "yes", "no", "asha"),
        ("form_answer_cleared", "a_crying", "no", None, "asha"),
    ]
    assert {(asha, home, visit_id) for _, _, asha, home, visit_id in rows} == {
        (TEST_ASHA_ID, row.household_id, row.id)}


def test_saying_the_same_again_or_clearing_nothing_writes_nothing(client, session) -> None:
    row = a_visit(session)
    answer(client, row, "a_crying", "yes")
    before = dump(session)
    answer(client, row, "a_crying", "yes")
    answer(client, row, "a_pads", None)
    assert dump(session) == before


def test_it_never_changes_a_saved_field_or_the_recap(client, session) -> None:
    row = a_visit(session)
    fields = lambda: [f.model_dump() for f in session.exec(select(VisitField).order_by(VisitField.id))]  # noqa: E731
    before = (fields(), row.raw_text, row.saved_at)
    for key, value in (("d_limp", "yes"), ("action_taken", "भेजा"), ("a_meals", "2"), ("extra_note", "ठीक")):
        answer(client, row, key, value)
    session.refresh(row)
    assert (fields(), row.raw_text, row.saved_at) == before


def test_no_model_is_used(client, session, monkeypatch) -> None:
    from app.services.llm_client import LLMClient

    monkeypatch.setattr(LLMClient, "__init__", lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("no AI")))
    row = a_visit(session)
    answer(client, row, "a_meals", "3")
    assert view(client, row)["questions"]


def test_a_visit_saved_in_mock_mode_takes_answers_too(client, session) -> None:
    row = a_visit(session)
    row.is_mock = True
    session.add(row)
    session.commit()
    answer(client, row, "a_meals", "3")
    assert "a_meals" not in [q["key"] for q in view(client, row)["still_to_fill"]]


# --- scoping ---


def test_another_ashas_visit_a_draft_and_no_visit_give_the_same_404(client, session) -> None:
    theirs = visit(session, baby(session, asha_id=TEST_ASHA_ID + 1), fields=FULL)
    draft = visit(session, baby(session), fields=FULL, status="draft")
    before = dump(session)
    missing = client.post("/api/visits/9999/form-answers", json={"key": "a_meals", "value": "3"})
    assert missing.status_code == 404
    for row in (theirs, draft):
        for key in ("a_meals", "no_such_key"):  # not even the key is checked for her
            response = client.post(f"/api/visits/{row.id}/form-answers", json={"key": key, "value": "3"})
            assert (response.status_code, response.json()) == (404, missing.json())
    assert dump(session) == before


def test_it_needs_a_login(session) -> None:
    row = a_visit(session)
    app.dependency_overrides[get_session] = lambda: session
    try:
        response = TestClient(app).post(f"/api/visits/{row.id}/form-answers", json={"key": "a_meals", "value": "3"})
        assert response.status_code == 401
    finally:
        app.dependency_overrides.pop(get_session, None)


# --- what is still to fill ---


def keys(items) -> list[str]:
    return [item["key"] for item in items]


def test_the_demo_questions_come_first_then_the_rest_in_form_order(client, session) -> None:
    body = view(client, a_visit(session))
    assert keys(body["still_to_fill"]) == DEMO + REST
    assert keys(body["questions"]) == DEMO + REST
    assert body["ask_now"] == DEMO
    first = body["still_to_fill"][0]
    assert first == {"key": "a_meals", "label": "24 घंटे में माँ कितनी बार पूरा खाना खाती है", "type": "number"}
    assert view(client, session.get(Visit, 1), "en")["still_to_fill"][0]["label"] == (
        "No. of times mother takes full meal in 24 hrs")


def test_without_a_limit_it_is_plain_form_order(client, session, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "FORM_QUESTION_LIMIT", 0)
    body = view(client, a_visit(session))
    assert keys(body["still_to_fill"])[:4] == ["a_meals", "a_pads", "a_warm", "a_crying"]
    assert body["ask_now"] == keys(body["still_to_fill"]) and len(body["ask_now"]) == 19


def test_the_short_list_is_the_same_five_questions_and_empties_as_they_are_answered(client, session) -> None:
    row = a_visit(session)
    answer(client, row, "a_meals", "3")
    answer(client, row, "a_crying", "no")
    body = view(client, row)
    assert body["ask_now"] == ["a_pads", "c_pustules", "c_jaundice"]  # no sixth question moves up
    for key in ("a_pads", "c_pustules", "c_jaundice"):
        answer(client, row, key, "1" if key == "a_pads" else "no")
    body = view(client, row)
    assert (body["ask_now"], len(body["still_to_fill"])) == ([], 14)


def test_all_questions_show_the_answers_already_given(client, session) -> None:
    row = a_visit(session)
    answer(client, row, "a_pads", "2")
    answer(client, row, "a_warm", "na")
    answer(client, row, "extra_note", "दादी साथ थीं")
    body = view(client, row)
    found = {q["key"]: (q["answer"], q["answer_words"], q["unit"], q["group"]) for q in body["questions"]}
    assert found["a_pads"] == ("2", "2 पैड", "पैड", "माँ से पूछो")
    assert found["a_warm"] == ("na", "लागू नहीं", None, "माँ से पूछो")
    assert found["a_meals"][:2] == (None, None)
    assert body["extra_note"] == "दादी साथ थीं"


# --- the danger-sign check ---


@pytest.mark.parametrize("key", ["d_limp", "d_chest_indrawing", "d_umbilicus_pus"])
def test_yes_on_a_danger_row_after_no_is_pointed_out_and_nothing_is_changed(client, session, key) -> None:
    row = a_visit(session, fields=NO_SIGN)
    assert view(client, row)["checks"] == []
    answer(client, row, key, "yes")
    assert view(client, row)["checks"] == [MISMATCH]
    assert view(client, row, "en")["checks"] == [
        "You chose ‘No’ for danger signs, but here it is ‘Yes’. Please check."]
    saved = session.exec(select(VisitField).where(VisitField.field_key == "baby_danger_signs")).one()
    assert saved.polarity == "absent"
    answer(client, row, key, "no")
    assert view(client, row)["checks"] == []


@pytest.mark.parametrize("fields", [FULL, {"baby_danger_signs": {"source": "skipped"}}, {}])
def test_the_check_appears_only_when_she_had_saved_no(client, session, fields) -> None:
    row = a_visit(session, fields=fields)
    answer(client, row, "d_limp", "yes")
    assert view(client, row)["checks"] == []


def test_yes_on_another_row_is_not_a_danger_mismatch(client, session) -> None:
    row = a_visit(session, fields=NO_SIGN)
    answer(client, row, "c_jaundice", "yes")
    assert view(client, row)["checks"] == []


def test_answers_do_not_change_the_summary_card(client, session) -> None:
    row = a_visit(session)
    before = view(client, row)["summary"]
    answer(client, row, "d_limp", "yes")
    answer(client, row, "action_taken", "भेजा")
    assert view(client, row)["summary"] == before
