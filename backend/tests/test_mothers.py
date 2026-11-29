"""Redesign B: one linked record. Mother -> pregnancies and babies. Record only: no schedules."""

from datetime import date, timedelta

import pytest
from sqlmodel import select

from app.models import CareEntry, Household, Mother, Pregnancy, Visit
from app.services.mothers import link_mothers
from tests.test_register import (  # noqa: F401
    TODAY, URL, api, audit_rows, baby, clock, other_asha, problems, register, session,
)

MOTHERS = "/api/mothers"


def pregnant(api, name="लक्ष्मी देवी", **values) -> dict:
    response = api.post(MOTHERS, json={"name": name} | values)
    assert response.status_code == 201, response.text
    return response.json()


def mother(api, mother_id) -> dict:
    response = api.get(f"{MOTHERS}/{mother_id}")
    assert response.status_code == 200, response.text
    return response.json()


def entry(api, mother_id, kind, days_ago=0, **values):
    body = {"kind": kind, "entry_date": (TODAY - timedelta(days=days_ago)).isoformat()} | values
    return api.post(f"{MOTHERS}/{mother_id}/entries", json=body)


def baby_entry(api, household_id, kind, days_ago=0, **values):
    body = {"kind": kind, "entry_date": (TODAY - timedelta(days=days_ago)).isoformat()} | values
    return api.post(f"{URL}/{household_id}/entries", json=body)


def deliver(api, mother_id, days_ago=0, place="institution"):
    return api.post(f"{MOTHERS}/{mother_id}/delivery",
                    json={"delivery_date": (TODAY - timedelta(days=days_ago)).isoformat(), "delivery_place": place})


# --- registering a pregnant woman ---


def test_a_pregnant_woman_needs_only_a_name(api) -> None:
    made = pregnant(api)
    assert (made["name"], made["village"], made["status"], made["babies"], made["entries"]) == (
        "लक्ष्मी देवी", "मानपुरा", "pregnant", [], [])
    (one,) = made["pregnancies"]
    assert (one["registered_on"], one["edd"], one["delivery_date"]) == (TODAY.isoformat(), None, None)


def test_the_expected_date_is_what_she_enters_and_is_never_worked_out(api) -> None:
    made = pregnant(api, edd="2026-07-01")
    assert made["pregnancies"][0]["edd"] == "2026-07-01"
    (row,) = api.get(MOTHERS).json()
    assert (row["status"], row["edd"], row["baby_count"]) == ("pregnant", "2026-07-01", 0)


@pytest.mark.parametrize(
    ("values", "problem"),
    [
        ({"name": " "}, ("name", "required")),
        ({"name": "म" * 81}, ("name", "too_long")),
        ({"name": "A", "note": "9876543210"}, ("note", "has_long_number")),
        ({"name": "A", "edd": (TODAY - timedelta(days=61)).isoformat()}, ("edd", "out_of_range")),
        ({"name": "A", "edd": (TODAY + timedelta(days=301)).isoformat()}, ("edd", "out_of_range")),
    ],
)
def test_bad_pregnancy_details_are_422(api, session, values, problem) -> None:
    assert problem in problems(api.post(MOTHERS, json=values))
    assert session.exec(select(Mother)).all() == []


def test_nothing_extra_is_accepted(api) -> None:
    assert api.post(MOTHERS, json={"name": "A", "phone": "1"}).status_code == 422


# --- one record, never two ---


def test_a_name_already_on_her_list_is_asked_about_not_merged(api, session) -> None:
    first = pregnant(api, "सुनीता देवी")
    response = api.post(MOTHERS, json={"name": "सुनीता  देवी।"})
    assert response.status_code == 409
    assert response.json()["detail"] == {"problem": "mother_exists", "mothers": [
        {"id": first["id"], "name": "सुनीता देवी", "village": "मानपुरा", "baby_count": 0, "pregnant": True,
         "display_name": "सुनीता देवी", "display_village": "मानपुरा"}]}
    # "No, another woman": a second profile, on purpose.
    second = pregnant(api, "सुनीता देवी", new_mother=True)
    assert second["id"] != first["id"]


def test_a_new_baby_is_linked_to_the_chosen_mother(api, session) -> None:
    woman = pregnant(api)
    response = api.post(URL, json=baby(days_old=0, mother_name=woman["name"]))
    assert response.json()["detail"]["problem"] == "mother_exists"
    made = register(api, days_old=0, mother_name="spelt differently", mother_id=woman["id"])
    assert (made["mother_id"], made["mother_name"]) == (woman["id"], "लक्ष्मी देवी")
    assert [b["id"] for b in mother(api, woman["id"])["babies"]] == [made["id"]]
    assert len(session.exec(select(Mother)).all()) == 1


def test_a_baby_of_a_new_woman_gets_a_profile_too(api, session) -> None:
    made = register(api)
    woman = mother(api, made["mother_id"])
    assert (woman["name"], woman["status"], [b["id"] for b in woman["babies"]]) == ("मीरा", "mother", [made["id"]])


def test_twins_share_one_mother(api, session) -> None:
    first = register(api, twin=True, twin_order=1)
    second = register(api, twin=True, twin_order=2)
    assert first["mother_id"] == second["mother_id"]
    assert len(session.exec(select(Mother)).all()) == 1


def test_adding_her_newborn_records_the_delivery(api, session) -> None:
    woman = pregnant(api, edd=(TODAY + timedelta(days=5)).isoformat())
    made = register(api, days_old=0, mother_id=woman["id"], delivery_place="home")
    after = mother(api, woman["id"])
    assert after["status"] == "mother"
    assert (after["pregnancies"][0]["delivery_date"], after["pregnancies"][0]["delivery_place"]) == (
        TODAY.isoformat(), "home")
    assert "delivery_recorded" in [r[0] for r in audit_rows(session)]
    assert made["mother_id"] == woman["id"]


def test_an_older_baby_does_not_end_a_newer_pregnancy(api) -> None:
    woman = pregnant(api)
    register(api, days_old=30, mother_id=woman["id"])
    assert mother(api, woman["id"])["status"] == "pregnant"


def test_delivery_can_be_recorded_on_its_own_once(api) -> None:
    woman = pregnant(api)
    assert deliver(api, woman["id"], days_ago=1).status_code == 200
    assert mother(api, woman["id"])["pregnancies"][0]["delivery_date"] == (TODAY - timedelta(days=1)).isoformat()
    again = deliver(api, woman["id"])
    assert again.status_code == 409 and again.json()["detail"]["problem"] == "no_active_pregnancy"


def test_a_delivery_date_cannot_be_in_the_future(api) -> None:
    assert ("delivery_date", "in_future") in problems(deliver(api, pregnant(api)["id"], days_ago=-1))


def test_a_later_pregnancy_is_added_to_the_same_woman(api) -> None:
    made = register(api)
    again = pregnant(api, "मीरा", mother_id=made["mother_id"])
    assert (again["id"], again["status"], len(again["babies"])) == (made["mother_id"], "pregnant", 1)
    response = api.post(MOTHERS, json={"name": "मीरा", "mother_id": made["mother_id"]})
    assert response.json()["detail"]["problem"] == "already_pregnant"


# --- entries: what she writes, nothing worked out ---


def test_anc_while_pregnant_and_pnc_after_delivery(api) -> None:
    woman = pregnant(api)
    assert entry(api, woman["id"], "anc", 2, note="पहली जाँच").status_code == 201
    early = entry(api, woman["id"], "pnc")
    assert early.status_code == 409 and early.json()["detail"]["problem"] == "not_delivered"
    deliver(api, woman["id"], days_ago=1)
    assert entry(api, woman["id"], "pnc", note="घर गई").status_code == 201
    late = entry(api, woman["id"], "anc")
    assert late.status_code == 409 and late.json()["detail"]["problem"] == "no_active_pregnancy"
    kept = mother(api, woman["id"])["entries"]
    assert [(e["kind"], e["note"]) for e in kept] == [("pnc", "घर गई"), ("anc", "पहली जाँच")]  # newest first


def test_baby_entries_are_kept_as_written(api) -> None:
    made = register(api, days_old=40)
    assert baby_entry(api, made["id"], "weight", 1, value="४.२").status_code == 201
    assert baby_entry(api, made["id"], "immunisation", 2, value="BCG, जैसा कार्ड पर").status_code == 201
    assert baby_entry(api, made["id"], "hbyc", note="घर गई").status_code == 201
    rows = api.get(f"{URL}/{made['id']}/entries").json()
    assert [(r["kind"], r["value"], r["note"]) for r in rows] == [
        ("hbyc", None, "घर गई"), ("weight", "4.2", ""), ("immunisation", "BCG, जैसा कार्ड पर", "")]
    # No due date, next date, status or advice is ever produced.
    assert set(rows[0]) == {"id", "kind", "entry_date", "value", "note"}


@pytest.mark.parametrize(
    ("kind", "values", "problem"),
    [
        ("weight", {}, ("value", "required")),
        ("weight", {"value": "चार किलो"}, ("value", "not_a_number")),
        ("weight", {"value": "0"}, ("value", "not_a_number")),
        ("weight", {"value": "4200"}, ("value", "not_a_number")),
        ("immunisation", {"value": "  "}, ("value", "required")),
        ("immunisation", {"value": "x" * 81}, ("value", "too_long")),
        ("hbyc", {"value": "x"}, ("value", "not_used")),
        ("hbyc", {"note": "n" * 501}, ("note", "too_long")),
        ("hbyc", {"note": "फ़ोन 98765 43210"}, ("note", "has_long_number")),
    ],
)
def test_bad_entries_are_422(api, session, kind, values, problem) -> None:
    made = register(api)
    assert problem in problems(baby_entry(api, made["id"], kind, **values))
    assert session.exec(select(CareEntry)).all() == []


def test_entry_dates_must_make_sense(api) -> None:
    made = register(api, days_old=3)
    assert ("entry_date", "in_future") in problems(baby_entry(api, made["id"], "hbyc", -1))
    assert ("entry_date", "before_birth") in problems(baby_entry(api, made["id"], "hbyc", 4))
    woman = pregnant(api)
    assert ("entry_date", "too_old") in problems(entry(api, woman["id"], "anc", 301))


def test_the_wrong_kind_for_the_page_is_422(api) -> None:
    made = register(api)
    assert baby_entry(api, made["id"], "anc").status_code == 422
    assert entry(api, made["mother_id"], "weight", value="4").status_code == 422


def test_the_same_entry_twice_is_refused(api, session) -> None:
    made = register(api)
    assert baby_entry(api, made["id"], "hbyc", note="a").status_code == 201
    again = baby_entry(api, made["id"], "hbyc", note="a")
    assert again.status_code == 409 and again.json()["detail"]["problem"] == "same_entry"
    assert len(session.exec(select(CareEntry)).all()) == 1


def test_every_write_is_audited_with_the_asha(api, session) -> None:
    woman = pregnant(api)
    entry(api, woman["id"], "anc", note="x")
    deliver(api, woman["id"])
    made = register(api, days_old=0, mother_id=woman["id"])
    baby_entry(api, made["id"], "weight", value="3")
    rows = audit_rows(session)
    assert [r[0] for r in rows] == [
        "pregnancy_registered", "care_entry_added", "delivery_recorded", "baby_registered", "care_entry_added"]
    assert {r[1] for r in rows} == {1}
    assert [r[3].get("mother_id") for r in rows] == [woman["id"]] * 5


def test_the_mother_page_holds_her_babies_visits(api, session) -> None:
    made = register(api)
    session.add(Visit(household_id=made["id"], visit_day=3, status="saved", asha_id=1,
                      saved_at=Visit().created_at))
    session.commit()
    (visit,) = mother(api, made["mother_id"])["visits"]
    assert (visit["household_id"], visit["visit_day"]) == (made["id"], 3)


# --- each ASHA only her own ---


def test_another_asha_sees_and_changes_nothing(api, session) -> None:
    woman = pregnant(api)
    made = register(api, days_old=0, mother_id=woman["id"])
    before = len(audit_rows(session))
    other_asha(session)
    assert api.get(MOTHERS).json() == []
    calls = [
        lambda i, h: api.get(f"{MOTHERS}/{i}"),
        lambda i, h: entry(api, i, "pnc"),
        lambda i, h: deliver(api, i),
        lambda i, h: api.post(MOTHERS, json={"name": "A", "mother_id": i}),
        lambda i, h: api.post(URL, json=baby(days_old=1, mother_id=i)),
        lambda i, h: api.get(f"{URL}/{h}/entries"),
        lambda i, h: baby_entry(api, h, "hbyc"),
    ]
    for call in calls:
        theirs, nobody = call(woman["id"], made["id"]), call(999, 999)
        assert theirs.status_code == nobody.status_code == 404 and theirs.json() == nobody.json()
    assert len(audit_rows(session)) == before
    # The same name at another ASHA is not "already there".
    pregnant(api, woman["name"])


# --- babies saved before mothers had profiles ---


def old_baby(session, name, born, asha_id=1) -> int:
    home = Household(mother_name=name, baby_name="", village="V", delivery_type="home",
                     birth_date=born, asha_id=asha_id)
    session.add(home)
    session.commit()
    return home.id


def test_old_babies_get_profiles_and_only_twins_share_one(api, session) -> None:
    one = old_baby(session, "गीता", TODAY)
    twin = old_baby(session, "गीता।", TODAY)
    other_day = old_baby(session, "गीता", TODAY - timedelta(days=9))  # maybe another woman
    theirs = old_baby(session, "गीता", TODAY, asha_id=2)
    nobody = old_baby(session, "गीता", TODAY, asha_id=None)

    assert link_mothers(session) == 3
    assert link_mothers(session) == 0  # once

    links = {h.id: h.mother_id for h in session.exec(select(Household))}
    assert links[one] == links[twin]
    assert len({links[one], links[other_day], links[theirs]}) == 3
    assert links[nobody] is None
    assert [r[0] for r in audit_rows(session)] == ["mother_linked"] * 4


def test_each_note_stays_with_the_pregnancy_it_was_written_in(api) -> None:
    woman = pregnant(api)
    first = woman["pregnancies"][0]["id"]
    entry(api, woman["id"], "anc", 3, note="first")
    deliver(api, woman["id"], days_ago=2)
    entry(api, woman["id"], "pnc", 1, note="after first")
    second = pregnant(api, woman["name"], mother_id=woman["id"])["pregnancies"][0]["id"]
    entry(api, woman["id"], "anc", 0, note="second")
    kept = {e["note"]: e["pregnancy_id"] for e in mother(api, woman["id"])["entries"]}
    assert kept == {"first": first, "after first": first, "second": second}


def test_a_pnc_note_for_a_mother_with_no_pregnancy_record_has_none(api) -> None:
    made = register(api)
    entry(api, made["mother_id"], "pnc", note="x")
    assert [e["pregnancy_id"] for e in mother(api, made["mother_id"])["entries"]] == [None]
