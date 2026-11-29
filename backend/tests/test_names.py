"""P13 part A: names and villages in the chosen language. Typed names only: nothing is
transliterated. Invented names."""

from datetime import datetime, timezone

import pytest
from sqlalchemy import text
from sqlmodel import create_engine, select
from sqlmodel.pool import StaticPool

from app.db import create_db_and_tables
from app.models import Asha, Household, Mother
from app.services.names import pick, script_pair
from scripts.seed import seed
from tests.test_register import TODAY, URL, api, baby, clock, other_asha, register, session  # noqa: F401
from tests.test_visit_records import FULL, visit


@pytest.fixture
def village_names(session):
    me = session.get(Asha, 1)
    me.name_hi, me.name_en = "टेस्ट आशा", "Test ASHA"
    me.village_hi, me.village_en = "मानपुरा", "Manpura"
    session.add(me)
    session.commit()


def meera(api, **more) -> dict:
    return register(api, 10, mother_name="मीरा", mother_name_other="Meera", **more)


def test_the_matching_name_else_the_single_stored_one() -> None:
    assert pick("मीरा", "मीरा", "Meera", "en") == "Meera"
    assert pick("मीरा", "मीरा", "Meera", "hi") == "मीरा"
    assert pick("मीरा", None, None, "en") == "मीरा"
    assert pick("Meera", None, "", "hi") == "Meera"


@pytest.mark.parametrize("typed, other, expected", [
    ("मीरा", "Meera", ("मीरा", "Meera")),
    ("Meera", "मीरा", ("मीरा", "Meera")),
    ("मीरा", "", (None, None)),  # one box only: nothing is made up for the other script
    # She called it the other script, so it takes the other place even if it looks the same.
    ("Meera", "Mira", ("Mira", "Meera")),
])
def test_each_typed_name_takes_the_place_of_its_script(typed, other, expected) -> None:
    assert script_pair(typed, other) == expected


@pytest.mark.parametrize("lang, mother, village", [("en", "Meera", "Manpura"), ("hi", "मीरा", "मानपुरा")])
def test_every_reply_with_a_name_gives_it_in_the_language_asked_for(
    api, session, village_names, lang, mother, village
) -> None:
    made = meera(api)
    home = session.get(Household, made["id"])
    saved = visit(session, home, 3, FULL, when="2026-03-19T06:00")

    def get(path: str):
        response = api.get(f"{path}{'&' if '?' in path else '?'}lang={lang}")
        assert response.status_code == 200, response.text
        return response.json()

    rows = [
        get(URL)[0], get(f"{URL}/records")[0], get(f"{URL}/{home.id}"), get(f"/api/visits/{saved.id}"),
        get("/api/reports/visits?month=2026-03")[0], get(f"/api/mothers/{home.mother_id}")["babies"][0],
    ]
    for row in rows:
        assert row["mother_display_name"] == mother
        assert row["mother_name"] == "मीरा"  # what is stored is never rewritten
    assert [get(URL)[0]["display_village"], get(f"{URL}/{home.id}")["display_village"]] == [village, village]
    listed = get("/api/mothers")[0]
    assert (listed["display_name"], listed["display_village"]) == (mother, village)
    me = get("/api/auth/me")
    assert (me["display_name"], me["display_village"]) == (
        ("Test ASHA", "Manpura") if lang == "en" else ("टेस्ट आशा", "मानपुरा"))


def test_hindi_is_the_default_and_a_single_name_is_used_for_both(api, session, village_names) -> None:
    register(api, 10, mother_name="सीता")
    for query in ("", "?lang=hi", "?lang=en"):
        assert api.get(URL + query).json()[0]["mother_display_name"] == "सीता"
    assert api.get(URL + "?lang=fr").status_code == 422


def test_a_baby_name_has_its_own_pair_and_an_edit_drops_the_old_pair(api, village_names) -> None:
    made = meera(api, baby_name="मुन्नी", baby_name_other="Munni")
    one = f"{URL}/{made['id']}"
    assert api.get(one + "?lang=en").json()["display_name"] == "Munni"
    assert api.post(one + "/edit", json={"baby_name": "गुड़िया"}).status_code == 200
    assert api.get(one + "?lang=en").json()["display_name"] == "गुड़िया"


def test_no_baby_name_means_no_display_name(api, village_names) -> None:
    meera(api)
    assert api.get(URL + "?lang=en").json()[0]["display_name"] == ""


def test_another_village_has_no_borrowed_pair(api, village_names) -> None:
    meera(api, village="रामगढ़")
    assert api.get(URL + "?lang=en").json()[0]["display_village"] == "रामगढ़"


def test_a_second_baby_of_a_known_mother_keeps_her_pair(api, session, village_names) -> None:
    first = meera(api)
    mother_id = first["mother_id"]
    register(api, 4, mother_id=mother_id, mother_name_other="Someone Else")
    assert {row["mother_display_name"] for row in api.get(URL + "?lang=en").json()} == {"Meera"}


def test_the_which_woman_question_names_her_in_the_language(api, village_names) -> None:
    meera(api)
    response = api.post(URL + "?lang=en", json=baby(2, mother_name="मीरा"))
    assert response.status_code == 409
    woman = response.json()["detail"]["mothers"][0]
    assert (woman["name"], woman["display_name"], woman["display_village"]) == ("मीरा", "Meera", "Manpura")


def test_a_pregnant_woman_can_have_both_names(api, village_names) -> None:
    response = api.post("/api/mothers?lang=en", json={"name": "लता", "name_other": "Lata"})
    assert response.status_code == 201, response.text
    assert (response.json()["display_name"], response.json()["display_village"]) == ("Lata", "Manpura")


@pytest.mark.parametrize("field", ["mother_name_other", "baby_name_other"])
def test_the_other_script_boxes_have_the_same_limits(api, field) -> None:
    for value, problem in (("a" * 81, "too_long"), ("98765 43210", "has_long_number")):
        response = api.post(URL, json=baby(3, **{field: value}))
        assert response.status_code == 422
        assert {(p["field"], p["problem"]) for p in response.json()["detail"]} == {(field, problem)}


def test_records_and_the_form_pdf_use_the_name_in_the_language(api, session, village_names) -> None:
    made = meera(api)
    saved = visit(session, session.get(Household, made["id"]), 3, FULL, when="2026-03-19T06:00")
    from app.services.form_pdf import build_form
    from app.services.rules import load_rules

    for lang, mother, village, asha in (("en", "Meera", "Manpura", "Test ASHA"), ("hi", "मीरा", "मानपुरा", "टेस्ट आशा")):
        data = build_form(session, session.get(Household, made["id"]), session.get(Asha, 1), load_rules(), lang)
        header = [value for _, value in data.header]
        assert mother in header and village in header and asha in header
        body = api.get(f"/api/visits/{saved.id}/records?lang={lang}").text
        assert mother in body
        assert ("मीरा" in body) is (lang == "hi")


def test_the_seed_names_every_demo_person_and_village_in_both_scripts(session) -> None:
    seed(session, TODAY)
    ashas = session.exec(select(Asha).where(Asha.is_demo == True)).all()  # noqa: E712
    demo = {asha.id for asha in ashas}
    people = [*ashas, *(m for m in session.exec(select(Mother)) if m.asha_id in demo)]
    for person in people:
        assert person.name_hi and person.name_en and person.name_en.isascii(), person.name
        assert person.village_hi and person.village_en and person.village_en.isascii(), person.name
    for home in session.exec(select(Household)):
        if home.asha_id in demo:
            assert home.village_hi and home.village_en and home.village_en.isascii()


def test_an_older_database_gains_the_name_columns_and_keeps_its_rows() -> None:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    with engine.begin() as connection:
        connection.execute(text(
            "CREATE TABLE mother (id INTEGER PRIMARY KEY, asha_id INTEGER, name VARCHAR, village VARCHAR, "
            "note VARCHAR, created_at DATETIME)"))
        connection.execute(text(
            "INSERT INTO mother VALUES (1, 1, 'मीरा', 'V', '', :now)"), {"now": datetime.now(timezone.utc)})
    create_db_and_tables(engine)
    with engine.connect() as connection:
        row = connection.execute(text("SELECT name, name_hi, name_en, village_en FROM mother")).one()
    assert tuple(row) == ("मीरा", None, None, None)
