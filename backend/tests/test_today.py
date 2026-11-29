"""P13 part B: the Today page's four buckets, the schedule states, and a demo seed that makes
sense on any day. Invented data, fixed dates."""

from datetime import date, datetime, timedelta, timezone

import pytest
from sqlmodel import select

from app.config import get_settings
from app.models import Asha, Household, Visit
from app.routers.households import get_today
from app.services import clock as app_clock
from app.services.records import local_time
from app.services.rules import load_rules
from app.services.scheduling import due_visits, next_visit_after
from app.services.today import today_view
from scripts.seed import seed
from tests.conftest import TEST_ASHA_ID
from tests.test_register import TODAY, URL, api, clock, other_asha, register, session  # noqa: F401
from tests.test_visit_records import visit

TODAY_URL = "/api/today"
BUCKETS = ("overdue", "due_today", "done_today", "coming")


def at(session, days_old: int, saved: dict[int, str] | None = None, *, mother="सीता", asha_id=TEST_ASHA_ID):
    """A baby of this age with visits saved at the given UTC times."""
    home = Household(mother_name=mother, baby_name="", village="V", delivery_type="institutional",
                     birth_date=TODAY - timedelta(days=days_old), asha_id=asha_id)
    session.add(home)
    session.commit()
    for day, when in (saved or {}).items():
        visit(session, home, day, when=when)
    return home


def buckets(api, **params) -> dict[str, list[tuple[int, int]]]:
    reply = api.get(TODAY_URL, params=params).json()
    return {name: [(row["household_id"], row["visit_day"]) for row in reply[name]] for name in BUCKETS}


def noon(days_ago: int) -> str:
    return f"{(TODAY - timedelta(days=days_ago)).isoformat()}T06:30"


def test_each_baby_is_in_exactly_one_bucket(api, session) -> None:
    late = at(session, 10, {3: noon(7)})  # day 7 was due 3 days ago
    due = at(session, 7, {3: noon(4)})
    done = at(session, 21, {3: noon(18), 7: noon(14), 14: noon(7), 21: noon(0)})  # day 28 in a week
    soon = at(session, 5, {3: noon(2)})
    at(session, 15, {3: noon(12), 7: noon(8), 14: noon(1)})  # day 21 in 6 days: coming
    reply = buckets(api)
    assert reply["overdue"] == [(late.id, 7)]
    assert reply["due_today"] == [(due.id, 7)]
    assert reply["done_today"] == [(done.id, 21)]
    assert [pair[0] for pair in reply["coming"]][0] == soon.id
    listed = [home for rows in reply.values() for home, _ in rows]
    assert len(listed) == len(set(listed)) == 5


def test_coming_stops_after_seven_days(api, session) -> None:
    at(session, 0, mother="a")  # day 3 in 3 days
    seven = at(session, 14, {3: noon(11), 7: noon(7), 14: noon(0)}, mother="b")  # done today
    at(session, 29, {3: noon(26), 7: noon(22), 14: noon(15), 21: noon(8), 28: noon(1)}, mother="c")  # 42: 13 days
    in_seven = at(session, 7, {3: noon(4), 7: noon(1)}, mother="d")  # day 14 in exactly 7 days
    reply = buckets(api)
    assert [day for _, day in reply["coming"]] == [3, 14]
    assert reply["coming"][-1][0] == in_seven.id
    assert reply["done_today"] == [(seven.id, 14)]


def test_work_still_waiting_comes_before_a_visit_done_today(api, session) -> None:
    still_late = at(session, 14, {14: noon(0)})  # days 3 and 7 are still not saved
    also_due = at(session, 7, {3: noon(0)}, mother="x")  # saved day 3 today, day 7 is today too
    reply = buckets(api)
    assert (reply["overdue"], reply["due_today"], reply["done_today"]) == (
        [(still_late.id, 3)], [(also_due.id, 7)], [])


def test_a_card_says_how_late_and_which_record_to_open(api, session) -> None:
    at(session, 10, {3: noon(7)})
    done = at(session, 21, {3: noon(18), 7: noon(14), 14: noon(7), 21: noon(0)}, mother="x")
    reply = api.get(TODAY_URL).json()
    assert reply["date"] == TODAY.isoformat()
    assert (reply["overdue"][0]["days_late"], reply["overdue"][0]["visit_id"]) == (3, None)
    card = reply["done_today"][0]
    assert card["visit_id"] == session.exec(
        select(Visit.id).where(Visit.household_id == done.id, Visit.visit_day == 21)).one()
    assert card["due_date"] == TODAY.isoformat()
    assert card["mother_display_name"] == "x"


def test_it_shows_only_her_babies_and_needs_a_login(api, session) -> None:
    at(session, 7, asha_id=2)
    assert buckets(api) == {name: [] for name in BUCKETS}
    other_asha(session)
    assert len(buckets(api)["overdue"]) == 1
    from app.main import app
    from app.routers.deps import current_asha

    app.dependency_overrides.pop(current_asha)
    assert api.get(TODAY_URL).status_code == 401


def test_reading_today_writes_nothing(api, session) -> None:
    at(session, 7, {3: noon(0)})
    before = list(session.connection().connection.driver_connection.iterdump())
    api.get(TODAY_URL)
    assert list(session.connection().connection.driver_connection.iterdump()) == before


# --- the date is India's, wherever the server is ---


def test_today_is_the_date_in_the_set_time_zone(monkeypatch) -> None:
    late_evening_utc = datetime(2026, 3, 19, 20, 0, tzinfo=timezone.utc)  # 01:30 on the 20th in India
    monkeypatch.setattr(app_clock, "now_utc", lambda: late_evening_utc)
    assert get_settings().APP_TIMEZONE == "Asia/Kolkata"
    assert get_today() == date(2026, 3, 20)
    monkeypatch.setattr(get_settings(), "APP_TIMEZONE", "UTC")
    assert get_today() == date(2026, 3, 19)


def test_a_saved_time_belongs_to_the_day_in_that_zone() -> None:
    assert local_time(datetime(2026, 3, 19, 20, 0)).date() == date(2026, 3, 20)


def test_a_visit_saved_just_after_midnight_in_india_is_done_today(api, session) -> None:
    home = at(session, 3, {3: "2026-03-19T19:00"})  # 00:30 on 20 March in India
    assert buckets(api)["done_today"] == [(home.id, 3)]


# --- the schedule on a baby's page and in Records ---


def test_each_schedule_line_says_when_it_was_done_or_how_late_it_is(api, session) -> None:
    home = at(session, 10, {3: noon(6)})
    visits = api.get(f"{URL}/{home.id}").json()["visits"]
    assert [(v["visit_day"], v["state"], v["done_on"], v["days_late"]) for v in visits] == [
        (3, "done", (TODAY - timedelta(days=6)).isoformat(), None),
        (7, "overdue", None, 3),
        *[(day, "upcoming", None, None) for day in (14, 21, 28, 42)],
    ]


@pytest.mark.parametrize("place, days", [("home", [1, 3, 7, 14, 21, 28, 42]), ("institution", [3, 7, 14, 21, 28, 42])])
def test_day_one_is_only_for_a_home_delivery(api, place, days) -> None:
    made = register(api, 0, delivery_place=place)
    assert [v["visit_day"] for v in made["visits"]] == days


def test_a_records_row_shows_the_last_and_the_next_visit(api, session) -> None:
    at(session, 14, {3: noon(11), 7: noon(7)})
    row = api.get(f"{URL}/records").json()[0]
    assert (row["last_visit_day"], row["last_visit_on"]) == (7, (TODAY - timedelta(days=7)).isoformat())
    assert (row["next_visit_day"], row["next_visit_due"]) == (14, TODAY.isoformat())


def test_a_records_row_with_no_saved_visit_has_no_last_visit(api, session) -> None:
    at(session, 1)
    row = api.get(f"{URL}/records").json()[0]
    assert (row["last_visit_day"], row["last_visit_on"]) == (None, None)


# --- the demo seed ---

DAYS = [date(2026, 11, 29), date(2026, 3, 1), date(2027, 1, 2)]


def demo_ashas(session):
    return session.exec(select(Asha).where(Asha.is_demo == True).order_by(Asha.id)).all()  # noqa: E712


@pytest.mark.parametrize("today", DAYS)
def test_the_seed_is_coherent_on_any_day(session, today) -> None:
    seed(session, today)
    rules = load_rules()
    for asha in demo_ashas(session):
        view = today_view(session, asha.id, today, rules)
        assert [len(getattr(view, name)) for name in BUCKETS] == [1, 2, 1, 2], asha.name
        for home in session.exec(select(Household).where(Household.asha_id == asha.id)):
            saved = {
                v.visit_day: local_time(v.saved_at).date()
                for v in session.exec(select(Visit).where(Visit.household_id == home.id))
            }
            for planned in due_visits(home.delivery_type, home.birth_date, set(saved), today, rules):
                if planned.state == "done":  # saved on the very day it was due
                    assert saved[planned.visit_day] == planned.due_date
    assert all(v.is_mock for v in session.exec(select(Visit)))


@pytest.mark.parametrize("today", DAYS)
def test_saving_a_seeded_visit_today_never_gives_a_next_visit_today(session, today) -> None:
    """The reported fault: day 28 saved today, then "day 42" on the same date. It came from
    old test data: a baby of 42 days with nothing saved, so day 28 was two weeks late."""
    seed(session, today)
    rules = load_rules()
    for asha in demo_ashas(session):
        view = today_view(session, asha.id, today, rules)
        for card in [*view.overdue, *view.due_today]:
            home = session.get(Household, card.household_id)
            done = {v.visit_day for v in session.exec(select(Visit).where(Visit.household_id == home.id))}
            coming = next_visit_after(
                home.delivery_type, home.birth_date, card.visit_day, done | {card.visit_day}, today, rules)
            assert coming is None or coming.due_date > today


def test_seeding_twice_adds_nothing(session) -> None:
    seed(session, DAYS[0])
    count = lambda: (len(session.exec(select(Household)).all()), len(session.exec(select(Visit)).all()))  # noqa: E731
    first = count()
    seed(session, DAYS[0] + timedelta(days=3))
    assert count() == first and first[0] == 12
