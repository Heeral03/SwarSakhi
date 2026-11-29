"""P8 step 1: demo login, sessions, lockout, and each ASHA seeing only her own records."""

import json
import logging
import re
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, create_engine, select
from sqlmodel.pool import StaticPool

from app.config import get_settings
from app.db import create_db_and_tables, get_session
from app.main import app
from app.models import Asha, AuditLog, Household, Visit, VisitField
from app.routers.households import get_today
from app.services import auth
from app.services.llm_client import get_llm_client
from scripts.seed import seed
from tests.conftest import FakeClient
from tests.test_confirm import QUOTES, RECAP, field_body
from app.services.extraction import extract
from app.services.rules import load_rules

TODAY = date(2026, 3, 20)
PIN_A, PIN_B = "4821", "7350"
PUBLIC = {
    ("get", "/api/health"), ("post", "/api/auth/login"), ("post", "/api/auth/logout"),
    ("get", "/api/auth/demo-accounts"),
}


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock(monkeypatch) -> Clock:
    fake = Clock()
    monkeypatch.setattr(auth, "limiter", auth.LoginLimiter(clock=fake))
    return fake


@pytest.fixture
def session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    create_db_and_tables(engine)
    with Session(engine) as db:
        yield db


@pytest.fixture
def world(session, clock):
    """Two ASHAs with one baby each. Real logins, no dependency shortcuts."""
    people = {}
    for key, pin in (("a", PIN_A), ("b", PIN_B)):
        asha = Asha(name=f"Test ASHA {key}", village_or_ward=f"Village {key}", pin_hash=auth.hash_pin(pin))
        session.add(asha)
        session.commit()
        home = Household(mother_name=f"Mother {key}", baby_name=f"Baby {key}", village="V", asha_id=asha.id,
                         delivery_type="institutional", birth_date=TODAY - timedelta(days=3))
        session.add(home)
        session.commit()
        people[key] = {"asha": asha.id, "home": home.id, "pin": pin}
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_today] = lambda: TODAY
    yield people
    app.dependency_overrides.clear()


def client() -> TestClient:
    return TestClient(app)


def login(who: dict, pin: str | None = None, http: TestClient | None = None):
    http = http or client()
    return http, http.post("/api/auth/login", json={"asha_id": who["asha"], "pin": pin or who["pin"]})


def logged_in(who: dict) -> TestClient:
    http, response = login(who)
    assert response.status_code == 200, response.text
    return http


# --- login ---


def test_login_sets_a_locked_down_cookie_and_me_answers(world) -> None:
    http, response = login(world["a"])
    assert response.json() == {
        "asha_id": world["a"]["asha"], "name": "Test ASHA a", "village_or_ward": "Village a",
        "display_name": "Test ASHA a", "display_village": "Village a",
        "name_hi": None, "name_en": None, "village_hi": None, "village_en": None,
    }
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie and "max-age=43200" in cookie
    assert "secure" not in cookie  # plain http on localhost
    assert http.get("/api/auth/me").json() == response.json()


def test_the_cookie_is_secure_behind_https(world) -> None:
    http = client()
    response = http.post("/api/auth/login", json={"asha_id": world["a"]["asha"], "pin": PIN_A},
                         headers={"X-Forwarded-Proto": "https"})
    assert "secure" in response.headers["set-cookie"].lower()


def test_wrong_pin_and_unknown_user_get_the_same_answer(world) -> None:
    _, wrong = login(world["a"], "0000")
    _, unknown = login({"asha": 9999, "pin": "0000"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json() == {"detail": "Wrong name or PIN."}
    assert "set-cookie" not in wrong.headers


@pytest.mark.parametrize("pin", ["12", "12345", "abcd", "१२३४", "", " 4821"])
def test_a_pin_that_is_not_four_digits_is_just_wrong(world, pin) -> None:
    http = client()
    response = http.post("/api/auth/login", json={"asha_id": world["a"]["asha"], "pin": pin})
    assert response.status_code == 401


@pytest.mark.parametrize("body", [{"pin": "4821"}, {"asha_id": "x", "pin": "4821"}, {"asha_id": 1, "pin": 4821}])
def test_a_bad_request_never_echoes_the_pin(world, body) -> None:
    response = client().post("/api/auth/login", json=body)
    assert response.status_code == 422
    assert "4821" not in response.text


def test_the_pin_is_stored_hashed_and_never_logged(world, session, caplog) -> None:
    with caplog.at_level(logging.DEBUG):
        login(world["a"])
        login(world["a"], "9134")
    stored = session.get(Asha, world["a"]["asha"]).pin_hash
    assert stored.startswith("$argon2id$") and PIN_A not in stored
    assert PIN_A not in caplog.text and "9134" not in caplog.text


# --- lockout ---


def fail(who, times):
    return [login(who, "0000")[1].status_code for _ in range(times)]


def test_five_wrong_tries_lock_that_user_for_ten_minutes(world, clock) -> None:
    assert fail(world["a"], 5) == [401] * 5
    _, refused = login(world["a"])  # even the right PIN
    assert refused.status_code == 429 and refused.headers["retry-after"] == "600"
    assert login(world["b"])[1].status_code == 200  # only that user
    clock.now += 599
    assert login(world["a"])[1].status_code == 429
    clock.now += 2
    assert login(world["a"])[1].status_code == 200


def test_old_tries_do_not_count_and_success_starts_over(world, clock) -> None:
    fail(world["a"], 4)
    clock.now += 601
    assert fail(world["a"], 4) == [401] * 4
    assert login(world["a"])[1].status_code == 200
    assert fail(world["a"], 4) == [401] * 4
    assert login(world["a"])[1].status_code == 200


def test_an_unknown_user_locks_the_same_way(world) -> None:
    nobody = {"asha": 9999, "pin": "0000"}
    assert fail(nobody, 5) == [401] * 5
    assert login(nobody)[1].status_code == 429


def test_tries_in_flight_count_before_their_pin_is_checked(clock) -> None:
    limiter = auth.LoginLimiter(clock=clock)
    assert [limiter.start(1) for _ in range(5)] == [0] * 5  # five at once, none finished
    assert limiter.start(1) == 600


def test_the_limiter_forgets_stale_names(clock) -> None:
    limiter = auth.LoginLimiter(clock=clock)
    for key in range(2000):
        limiter.start(key)
    clock.now += 3600
    limiter.start(5000)
    assert len(limiter) == 1


# --- sessions ---


def test_logout_ends_that_session_even_if_the_cookie_is_kept(world) -> None:
    http, other = logged_in(world["a"]), logged_in(world["a"])
    stolen = http.cookies["asha_session"]
    assert http.post("/api/auth/logout").status_code == 204
    assert http.get("/api/auth/me").status_code == 401
    replay = client()
    replay.cookies.set("asha_session", stolen)
    assert replay.get("/api/auth/me").status_code == 401
    assert other.get("/api/auth/me").status_code == 200  # another phone stays signed in


def test_logout_without_a_session_is_fine(world) -> None:
    assert client().post("/api/auth/logout").status_code == 204


@pytest.mark.parametrize("change", ["tamper", "other_secret", "expired", "garbage", "deleted_asha"])
def test_a_bad_session_is_401(world, session, monkeypatch, change) -> None:
    http = logged_in(world["a"])
    token = http.cookies["asha_session"]
    if change == "tamper":
        owner, rest = token.split(".", 1)
        token = f"{world['b']['asha']}.{rest}"
    elif change == "other_secret":
        monkeypatch.setattr(get_settings(), "SESSION_SECRET", "z" * 40)
    elif change == "expired":
        monkeypatch.setattr(auth.time, "time", lambda: 4_000_000_000)
    elif change == "garbage":
        token = "not.a.real.token"
    else:
        session.delete(session.get(Household, world["a"]["home"]))
        session.delete(session.get(Asha, world["a"]["asha"]))
        session.commit()
    again = client()
    again.cookies.set("asha_session", token)
    assert again.get("/api/auth/me").status_code == 401


@pytest.mark.parametrize("secret", ["", "short", "replace-with-a-long-random-value", "x" * 31])
def test_a_missing_or_weak_secret_is_refused(monkeypatch, secret) -> None:
    monkeypatch.setattr(get_settings(), "SESSION_SECRET", secret)
    with pytest.raises(RuntimeError, match="SESSION_SECRET"):
        auth.check_secret()


# --- every endpoint needs a session ---


def all_routes() -> set[tuple[str, str]]:
    return {(method, path) for path, methods in app.openapi()["paths"].items() for method in methods}


def test_every_route_but_the_listed_ones_needs_a_session(world) -> None:
    assert PUBLIC <= all_routes()
    for method, path in all_routes() - PUBLIC:
        url = re.sub(r"\{\w+\}", "1", path) + ("?visit_day=3" if path == "/api/form" else "")
        response = client().request(method.upper(), url, json={} if method == "post" else None)
        assert response.status_code == 401, (method, path, response.status_code)


def test_extraction_without_a_session_spends_nothing(world) -> None:
    fake = FakeClient({})
    app.dependency_overrides[get_llm_client] = lambda: fake
    response = client().post("/api/visits/extract", json={"recap_text": "naal sookhi hai", "visit_day": 3})
    assert response.status_code == 401 and fake.calls == []
    assert logged_in(world["a"]).post(
        "/api/visits/extract", json={"recap_text": "naal sookhi hai", "visit_day": 3}).status_code == 200


# --- each ASHA sees only her own ---


def confirm_body(home_id: int) -> dict:
    result = extract(RECAP, 3, FakeClient(QUOTES), load_rules())
    kinds = {f["id"]: f["kind"] for f in load_rules()["fields"]}
    fields = {f.id: field_body(f, kinds[f.id]) for f in result.fields}
    fields["baby_weight"] |= {"source": "typed_edit", "value": "2.8", "number": "2.8"}
    fields["baby_temperature"] |= {"source": "dictated_fix", "value": "98.6 hai", "number": "98.6"}
    fields["baby_danger_signs"] |= {"source": "skipped"}
    return {"household_id": home_id, "visit_day": 3, "recap_text": RECAP,
            "fields": list(fields.values()), "skipped": ["baby_danger_signs"]}


def test_the_list_holds_only_her_babies(world) -> None:
    for key in ("a", "b"):
        rows = logged_in(world[key]).get("/api/households").json()
        assert [r["id"] for r in rows] == [world[key]["home"]]


def test_she_cannot_save_a_visit_for_another_baby(world, session) -> None:
    theirs = logged_in(world["b"]).post("/api/visits/confirm", json=confirm_body(world["a"]["home"]))
    nobody = logged_in(world["b"]).post("/api/visits/confirm", json=confirm_body(9999))
    assert theirs.status_code == nobody.status_code == 404
    assert theirs.json() == nobody.json()  # the answer does not show that the baby exists
    assert session.exec(select(Visit)).all() == []
    assert session.exec(select(AuditLog)).all() == session.exec(select(VisitField)).all() == []


@pytest.mark.parametrize("url", ["/api/visits/{}", "/api/visits/{}/output", "/api/visits/{}/output?lang=hi"])
def test_she_cannot_read_another_saved_visit_or_its_output(world, url) -> None:
    owner, other = logged_in(world["a"]), logged_in(world["b"])
    visit = owner.post("/api/visits/confirm", json=confirm_body(world["a"]["home"])).json()["visit_id"]
    assert owner.get(url.format(visit)).status_code == 200
    theirs, nobody = other.get(url.format(visit)), other.get(url.format(9999))
    assert theirs.status_code == nobody.status_code == 404 and theirs.json() == nobody.json()


def test_a_visit_must_match_both_owners(world, session) -> None:
    owner = logged_in(world["a"])
    visit_id = owner.post("/api/visits/confirm", json=confirm_body(world["a"]["home"])).json()["visit_id"]
    visit = session.get(Visit, visit_id)
    visit.asha_id = None  # an ownerless row belongs to nobody
    session.add(visit)
    session.commit()
    assert owner.get(f"/api/visits/{visit_id}").status_code == 404


def test_babies_with_no_owner_are_shown_to_nobody(world, session) -> None:
    session.add(Household(mother_name="M", baby_name="Orphan", village="V",
                          delivery_type="home", birth_date=TODAY))
    session.commit()
    names = [r["baby_name"] for key in "ab" for r in logged_in(world[key]).get("/api/households").json()]
    assert "Orphan" not in names


def test_the_visit_and_its_audit_rows_record_the_asha(world, session) -> None:
    body = confirm_body(world["a"]["home"])
    danger = next(f for f in body["fields"] if f["id"] == "baby_danger_signs")
    danger |= {"source": "dictated_fix", "polarity": "present", "added_signs": ["sust sa hai"]}
    body["skipped"] = []
    assert logged_in(world["a"]).post("/api/visits/confirm", json=body).status_code == 200
    assert session.exec(select(Visit)).one().asha_id == world["a"]["asha"]
    rows = session.exec(select(AuditLog)).all()
    assert [r.event for r in rows] == ["visit_confirmed", "danger_sign_added"]
    assert {(r.asha_id, r.household_id) for r in rows} == {(world["a"]["asha"], world["a"]["home"])}


# --- seed and the existing local database ---

ORPHAN_AUDIT = "INSERT INTO auditlog (visit_id, event, payload_json, created_at) VALUES (1,'visit_confirmed','{}','2026-01-01')"


def test_seed_makes_two_demo_ashas_with_six_babies_each(session, clock) -> None:
    seed(session, TODAY)
    seed(session, TODAY)  # safe to run twice
    ashas = session.exec(select(Asha).order_by(Asha.id)).all()
    assert [(a.name, a.village_or_ward, a.is_demo) for a in ashas] == [
        ("आशा देवी", "मानपुरा", True), ("सुनीता", "रामगढ़", True)]
    homes = session.exec(select(Household).order_by(Household.id)).all()
    assert sorted(h.asha_id for h in homes) == [ashas[0].id] * 6 + [ashas[1].id] * 6
    assert [h.mother_name for h in homes][:3] == ["पूजा देवी", "रेखा कुमारी", "कविता देवी"]
    assert len({h.mother_name for h in homes}) == 12
    assert all(h.baby_name == "" for h in homes)  # babies are known by their mother
    assert {h.village for h in homes if h.asha_id == ashas[0].id} == {"मानपुरा"}


def test_seed_gives_an_old_database_its_owners_and_keeps_the_audit_log(session) -> None:
    from sqlalchemy import text

    for n in (1, 2):
        session.add(Household(mother_name=f"Mock Mother {n}", baby_name=f"Mock Baby {n}", village="Village A",
                              delivery_type="home", birth_date=TODAY))
    session.add(Household(mother_name="Someone", baby_name="Else", village="V", delivery_type="home", birth_date=TODAY))
    session.commit()
    session.add(Visit(household_id=1, visit_day=1, status="saved"))
    session.commit()
    session.exec(text(ORPHAN_AUDIT))
    session.commit()

    seed(session, TODAY)

    ashas = [a.id for a in session.exec(select(Asha).order_by(Asha.id))]
    owners = {h.mother_name: (h.baby_name, h.asha_id) for h in session.exec(select(Household))}
    assert owners == {  # only placeholder rows are renamed and given an owner
        "पूजा देवी": ("", ashas[0]), "रेखा कुमारी": ("", ashas[1]), "Someone": ("Else", None)}
    assert session.exec(select(Visit)).one().asha_id == ashas[0]
    rows = session.exec(select(AuditLog).order_by(AuditLog.id)).all()
    assert (rows[0].event, rows[0].asha_id) == ("visit_confirmed", None)  # the old row is untouched
    renamed = [json.loads(r.payload_json) for r in rows if r.event == "demo_renamed"]
    assert renamed[0]["changes"] == {"mother_name": {"old": "Mock Mother 1", "new": "पूजा देवी"},
                                     "baby_name": {"old": "Mock Baby 1", "new": ""}}
    seed(session, TODAY)
    assert len(session.exec(select(AuditLog)).all()) == len(rows)  # renamed once


def test_seed_never_renames_a_baby_a_real_name_was_given_to(session) -> None:
    session.add(Household(mother_name="Mock Mother 1", baby_name="Asha ne rakha", village="V",
                          delivery_type="home", birth_date=TODAY))
    session.commit()
    seed(session, TODAY)
    home = session.exec(select(Household)).one()
    assert (home.mother_name, home.baby_name) == ("पूजा देवी", "Asha ne rakha")


def test_the_demo_list_shows_only_seeded_demo_accounts(world, session) -> None:
    assert client().get("/api/auth/demo-accounts").json() == []  # the test ASHAs are not demo ones
    seed(session, TODAY)
    listed = client().get("/api/auth/demo-accounts").json()
    assert [(d["name"], d["village_or_ward"], d["pin"]) for d in listed] == [
        ("आशा देवी", "मानपुरा", "1111"), ("सुनीता", "रामगढ़", "2222")]
    for account in listed:
        assert client().post("/api/auth/login",
                             json={"asha_id": account["asha_id"], "pin": account["pin"]}).status_code == 200


def test_old_audit_tables_gain_columns_and_stay_append_only() -> None:
    from sqlalchemy import text
    from sqlalchemy.exc import DatabaseError

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE auditlog (id INTEGER PRIMARY KEY, visit_id INTEGER, "
                                "event VARCHAR NOT NULL, payload_json VARCHAR NOT NULL, created_at DATETIME NOT NULL)"))
        connection.execute(text(ORPHAN_AUDIT))
    create_db_and_tables(engine)
    for statement in ("UPDATE auditlog SET asha_id = 1", "DELETE FROM auditlog"):
        with pytest.raises(DatabaseError, match="append only"):
            with engine.begin() as connection:
                connection.execute(text(statement))
