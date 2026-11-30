"""P7 step 0b: a daily cap on real LLM calls, and a short lockout for demo accounts."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, create_engine, select
from sqlmodel.pool import StaticPool

from app.config import Settings, get_settings
from app.db import create_db_and_tables, get_session
from app.main import app
from app.models import ExtractUsage
from app.routers.households import get_today
from app.services.llm_client import ExtractionError, LLMClient, get_llm_client
from tests.conftest import FakeClient, sign_in
from tests.test_auth import clock, fail, login, session, world  # noqa: F401

URL = "/api/visits/extract"
DAY = date(2026, 3, 20)


class Today:
    value = DAY


@pytest.fixture
def db(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'cap.db'}", connect_args={"check_same_thread": False})
    create_db_and_tables(engine)
    return engine


@pytest.fixture
def ask(db, monkeypatch):
    """ask(text) -> response. `ask.llm` is the fake model, `ask.today` the date."""
    fake, today = FakeClient({}), Today()

    def fresh():
        with Session(db) as s:
            yield s

    app.dependency_overrides[get_session] = fresh
    app.dependency_overrides[get_llm_client] = lambda: fake
    app.dependency_overrides[get_today] = lambda: today.value
    sign_in()
    monkeypatch.setattr(get_settings(), "EXTRACT_DAILY_CAP", 3)

    def _ask(text="naal sookhi hai"):
        return TestClient(app).post(URL, json={"recap_text": text, "visit_day": 3})

    _ask.llm, _ask.today = fake, today
    yield _ask
    app.dependency_overrides.clear()


def counted(db) -> dict[str, int]:
    with Session(db) as s:
        return {row.day: row.calls for row in s.exec(select(ExtractUsage))}


def test_each_real_call_is_counted_and_the_cap_stops_the_next(ask, db) -> None:
    assert [ask(f"baat {n}").status_code for n in range(3)] == [200, 200, 200]
    refused = ask("baat 4")
    assert refused.status_code == 429
    assert refused.json() == {"detail": {"code": "daily_cap"}}
    assert "retry-after" not in refused.headers
    assert len(ask.llm.calls) == 3 and counted(db) == {"2026-03-20": 3}


def test_replies_from_the_cache_are_not_counted_and_still_work_at_the_cap(ask, db, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "LLM_CACHE", True)
    for _ in range(5):
        assert ask("ek hi baat").status_code == 200
    assert counted(db) == {"2026-03-20": 1}
    ask("do"), ask("teen")
    assert ask("chaar").status_code == 429
    assert ask("ek hi baat").status_code == 200


def test_a_new_day_starts_from_zero(ask, db) -> None:
    for n in range(4):
        ask(f"baat {n}")
    ask.today.value = DAY + timedelta(days=1)
    assert ask("naya din").status_code == 200
    assert counted(db) == {"2026-03-20": 3, "2026-03-21": 1}


def test_a_call_that_fails_still_counts(ask, db) -> None:
    # It may have used quota at the provider, so the strict choice is to count it.
    ask.llm.error = ExtractionError("provider broke")
    assert ask().status_code == 502
    assert counted(db) == {"2026-03-20": 1}


def test_with_no_key_it_says_so_and_counts_nothing(ask, db) -> None:
    app.dependency_overrides[get_llm_client] = lambda: LLMClient(api_key="", base_url="http://x", model="m")
    for n in range(5):  # more than the cap: the message must not turn into "limit used up"
        reply = ask(f"baat {n}")
        assert (reply.status_code, reply.json()) == (503, {"detail": {"code": "key_not_set"}})
    assert counted(db) == {}


def test_a_cap_of_zero_stops_every_real_call(ask, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "EXTRACT_DAILY_CAP", 0)
    assert ask().json() == {"detail": {"code": "daily_cap"}}
    assert ask.llm.calls == []


def test_requests_that_never_reach_the_model_are_not_counted(ask, db) -> None:
    assert ask("   ").status_code == 422
    app.dependency_overrides.pop(next(k for k in app.dependency_overrides if k.__name__ == "current_asha"))
    assert ask().status_code == 401
    assert counted(db) == {}


def test_many_requests_at_once_cannot_pass_the_cap(ask, db) -> None:
    with ThreadPoolExecutor(8) as pool:
        codes = sorted(pool.map(lambda n: ask(f"baat {n}").status_code, range(12)))
    assert codes == [200] * 3 + [429] * 9
    assert counted(db) == {"2026-03-20": 3} and len(ask.llm.calls) == 3


def test_the_default_cap_is_40() -> None:
    assert Settings.model_fields["EXTRACT_DAILY_CAP"].default == 40


# --- demo accounts are locked for one minute ---


def make_demo(session, who) -> None:
    from app.models import Asha

    asha = session.get(Asha, who["asha"])
    asha.is_demo = True
    session.add(asha)
    session.commit()


def test_a_demo_account_is_locked_for_one_minute(world, session, clock) -> None:
    make_demo(session, world["a"])
    assert fail(world["a"], 5) == [401] * 5  # still five tries
    _, refused = login(world["a"])
    assert refused.status_code == 429 and refused.headers["retry-after"] == "60"
    clock.now += 59
    assert login(world["a"])[1].status_code == 429
    clock.now += 2
    assert fail(world["a"], 4) == [401] * 4  # a fresh five
    assert login(world["a"])[1].status_code == 200


def test_other_accounts_and_unknown_ids_stay_at_ten_minutes(world, session) -> None:
    make_demo(session, world["a"])
    for who in (world["b"], {"asha": 9999, "pin": "0000"}):
        fail(who, 5)
        assert login(who)[1].headers["retry-after"] == "600"
