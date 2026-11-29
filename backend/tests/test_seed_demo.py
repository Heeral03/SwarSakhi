"""P7 step 4: demo visits, saved through the same checks and audit trail as real ones."""

import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DatabaseError
from sqlmodel import Session, create_engine, select
from sqlmodel.pool import StaticPool

from app.db import create_db_and_tables
from app.models import Asha, AuditLog, CareEntry, Household, Mother, Pregnancy, Visit, VisitField
from app.services.monthly_summary import monthly_summary
from app.services.rules import load_rules
from app.services.visits import save_visit
from scripts.seed import seed
from scripts.seed_demo import seed_demo

ROOT = Path(__file__).resolve().parents[2]
TODAY = date(2026, 11, 28)


def naive(moment: datetime) -> datetime:
    """UTC without a zone, which is how SQLite gives times back."""
    return moment.astimezone(timezone.utc).replace(tzinfo=None) if moment.tzinfo else moment


@pytest.fixture
def session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    create_db_and_tables(engine)
    with Session(engine) as db:
        yield db


@pytest.fixture
def no_ai(monkeypatch):
    from app.services.llm_client import LLMClient

    def explode(*_a, **_k):
        raise AssertionError("demo data must not use the model")

    monkeypatch.setattr(LLMClient, "__init__", explode)
    monkeypatch.setattr(LLMClient, "complete", explode)


def prepared(session, today=TODAY) -> list[Asha]:
    seed(session, today)
    return session.exec(select(Asha).where(Asha.is_demo == True).order_by(Asha.id)).all()  # noqa: E712


def visit_ids(session) -> set[int]:
    return {v.id for v in session.exec(select(Visit))}


def test_the_normal_seed_makes_only_mock_visits_and_no_other_health_entries(session) -> None:
    prepared(session)
    visits = session.exec(select(Visit)).all()
    assert visits and all(v.is_mock is True for v in visits)
    assert session.exec(select(CareEntry)).all() == session.exec(select(Pregnancy)).all() == []
    assert {r.event for r in session.exec(select(AuditLog))} == {"mother_linked", "visit_confirmed"}


def test_nothing_runs_it_by_default() -> None:
    makefile = (ROOT / "Makefile").read_text()
    target = lambda name: makefile.split(f"\n{name}:", 1)[1].split("\n\n", 1)[0]  # noqa: E731
    assert "scripts.seed_demo" in target("seed-demo")
    assert "seed_demo" not in target("seed") and "seed-demo" not in target("seed")
    for name in ("install", "backend", "test", "phone"):
        assert "seed_demo" not in target(name) and "seed-demo" not in target(name)
    code = [*(ROOT / "backend/app").rglob("*.py"), ROOT / "backend/scripts/seed.py"]
    imports = re.compile(r"^\s*(from|import)\b.*seed_demo", re.M)
    assert not [str(p) for p in code if imports.search(p.read_text(encoding="utf-8"))]


# The month's first days and its end are the hard cases.
@pytest.mark.parametrize(
    "today", [date(2026, 11, 1), date(2026, 11, 2), date(2026, 11, 15), TODAY, date(2026, 12, 31), date(2026, 3, 1)]
)
def test_each_demo_asha_gets_visits_in_both_months(session, no_ai, today) -> None:
    ashas = prepared(session, today)
    seed_demo(session, today)
    last = (today.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    for asha in ashas:
        for month in (today.strftime("%Y-%m"), last):
            assert monthly_summary(session, asha.id, month, today, load_rules()).visits_done >= 1, (asha.id, month)
    for visit in session.exec(select(Visit)):
        home = session.get(Household, visit.household_id)
        assert (today - home.birth_date).days <= 42
        assert home.birth_date + timedelta(days=visit.visit_day) <= today  # none from the future


def test_the_report_has_something_to_show_for_every_count(session, no_ai) -> None:
    (first, _) = prepared(session)
    seed_demo(session, TODAY)
    months = [monthly_summary(session, first.id, m, TODAY, load_rules()) for m in ("2026-10", "2026-11")]
    assert sum(m.danger_sign_present for m in months) >= 1
    assert sum(m.with_not_taken for m in months) >= 1
    assert months[0].babies_visited >= 2 and months[0].overdue_now >= 1


def test_every_demo_visit_is_marked_mock_and_dated_in_the_past(session, no_ai) -> None:
    ashas = prepared(session)
    earlier = visit_ids(session)
    seed_demo(session, TODAY)
    visits = [v for v in session.exec(select(Visit)) if v.id not in earlier]
    assert visits and all(v.is_mock is True and v.status == "saved" for v in visits)
    assert {v.asha_id for v in visits} == {a.id for a in ashas}
    assert all(v.saved_at.date() <= TODAY for v in visits)
    babies = [session.get(Household, v.household_id) for v in visits]
    assert all(h.mother_name in ("शांति देवी", "बबीता कुमारी") and "नकली" in h.family_note for h in babies)


def test_every_demo_record_has_its_audit_rows_stamped_with_the_real_time(session, no_ai) -> None:
    prepared(session)
    earlier = len(session.exec(select(AuditLog)).all())
    seeded = visit_ids(session)
    before = datetime.now(timezone.utc).replace(tzinfo=None)
    seed_demo(session, TODAY)
    after = datetime.now(timezone.utc).replace(tzinfo=None)
    rows = session.exec(select(AuditLog).order_by(AuditLog.id)).all()[earlier:]
    assert all(before <= naive(row.created_at) <= after for row in rows)  # never backdated
    confirmed = {r.visit_id: json.loads(r.payload_json) for r in rows if r.event == "visit_confirmed"}
    added = [v for v in session.exec(select(Visit)) if v.id not in seeded]
    assert set(confirmed) == {v.id for v in added}
    for visit in added:
        payload = confirmed[visit.id]
        assert payload["ai_source"] == "mock" and payload["model"] is None
        assert payload["recap_text"] == visit.raw_text
        assert payload["mock_visit_dated"].startswith(visit.saved_at.date().isoformat())
        assert before.date() <= datetime.fromisoformat(payload["time"]).date() <= after.date()
    registered = {r.household_id for r in rows if r.event == "baby_registered"}
    assert registered == {v.household_id for v in added}
    for statement in ("DELETE FROM auditlog", "UPDATE auditlog SET event = 'x'"):
        with pytest.raises(DatabaseError, match="append only"):
            session.exec(text(statement))
        session.rollback()


def test_the_script_never_writes_the_audit_table_itself() -> None:
    source = (ROOT / "backend/scripts/seed_demo.py").read_text(encoding="utf-8")
    assert "AuditLog" not in source and "audit.log" not in source


def test_flags_are_resolved_and_marked_like_any_visit(session, no_ai) -> None:
    prepared(session)
    seed_demo(session, TODAY)
    rows = session.exec(select(VisitField)).all()
    assert any(r.needed_review for r in rows) and any(r.source == "skipped" for r in rows)


def test_running_it_twice_adds_nothing(session, no_ai) -> None:
    prepared(session)
    seed_demo(session, TODAY)
    count = lambda model: len(session.exec(select(model)).all())  # noqa: E731
    before = [count(m) for m in (Household, Visit, VisitField, AuditLog)]
    message = seed_demo(session, TODAY)
    assert [count(m) for m in (Household, Visit, VisitField, AuditLog)] == before
    assert "0 visits" in message


def test_only_demo_ashas_get_demo_data(session, no_ai) -> None:
    prepared(session)
    real = Asha(name="Real", village_or_ward="V", pin_hash="x")
    session.add(real)
    session.commit()
    seed_demo(session, TODAY)
    assert session.exec(select(Household).where(Household.asha_id == real.id)).all() == []
    assert session.exec(select(Visit).where(Visit.asha_id == real.id)).all() == []


def test_without_demo_ashas_it_does_nothing_and_says_so(session) -> None:
    assert "make seed" in seed_demo(session, TODAY)
    assert session.exec(select(Household)).all() == []


# --- the one change to the save path ---


def test_only_a_mock_visit_may_be_given_another_date(session) -> None:
    from app.schemas import ConfirmRequest

    real = ConfirmRequest(household_id=1, visit_day=3, recap_text="x", fields=[], ai_source="llm")
    with pytest.raises(ValueError, match="mock"):
        save_visit(session, Household(id=1, asha_id=1), real, None, TODAY, load_rules(),
                   visited_at=datetime(2026, 1, 1, tzinfo=timezone.utc))
    assert session.exec(select(Visit)).all() == []


def test_the_confirm_route_cannot_set_a_visit_date() -> None:
    from app.schemas import ConfirmRequest

    assert not {"visited_at", "saved_at"} & set(ConfirmRequest.model_fields)
    assert "visited_at" not in (ROOT / "backend/app/routers/visits.py").read_text()


def test_demo_babies_with_the_old_placeholder_names_are_renamed_not_duplicated(session, no_ai) -> None:
    ashas = prepared(session)
    session.add(Household(mother_name="नमूना माँ 1", baby_name="", village="V", delivery_type="institutional",
                          birth_date=TODAY - timedelta(days=39), asha_id=ashas[0].id))
    session.commit()
    seed(session, TODAY)
    names = [h.mother_name for h in session.exec(select(Household))]
    assert "नमूना माँ 1" not in names and names.count("शांति देवी") == 1


def test_demo_pregnancies_and_baby_notes_use_the_same_checked_path(session, no_ai) -> None:
    ashas = prepared(session)
    seed_demo(session, TODAY)
    for asha in ashas:
        waiting = [p for p in session.exec(select(Pregnancy).where(Pregnancy.asha_id == asha.id)) if not p.delivery_date]
        assert len(waiting) == 2 and all(p.edd and p.edd > TODAY for p in waiting)
        kinds = {e.kind for e in session.exec(select(CareEntry).where(CareEntry.asha_id == asha.id))}
        assert kinds == {"anc", "weight", "immunisation"}
    events = {r.event for r in session.exec(select(AuditLog))}
    assert {"pregnancy_registered", "care_entry_added"} <= events


def test_running_it_on_a_later_day_adds_no_second_woman(session, no_ai) -> None:
    prepared(session)
    seed_demo(session, TODAY - timedelta(days=9))
    count = lambda model: len(session.exec(select(model)).all())  # noqa: E731
    before = [count(m) for m in (Household, Mother, Pregnancy, CareEntry)]
    seed_demo(session, TODAY)
    assert [count(m) for m in (Household, Mother, Pregnancy, CareEntry)] == before


def test_a_real_woman_with_a_demo_name_is_left_alone(session, no_ai) -> None:
    ashas = prepared(session)
    session.add(Mother(asha_id=ashas[0].id, name="शांति देवी", village="V"))
    session.commit()
    seed_demo(session, TODAY)
    same = session.exec(select(Mother).where(Mother.name == "शांति देवी", Mother.asha_id == ashas[0].id)).all()
    assert len(same) == 2
    assert session.exec(select(Household).where(Household.mother_id == same[0].id)).all() == []
