"""P7 step 0a: twins share a mother and a birth date."""

from datetime import timedelta

import pytest
from sqlmodel import select

from app.models import Household, Visit
from tests.test_register import (  # noqa: F401
    TODAY, URL, api, audit_rows, baby, clock, correct, edit, other_asha, problems, register, session,
)


def twin(order, **values) -> dict:
    return baby(twin=True, twin_order=order, **values)


def add_twin(api, order, **values) -> dict:
    response = api.post(URL, json=twin(order, **values))
    assert response.status_code == 201, response.text
    return response.json()


def test_a_second_twin_is_allowed_and_both_carry_their_number(api) -> None:
    first, second = add_twin(api, 1), add_twin(api, 2)
    assert (first["twin_order"], second["twin_order"]) == (1, 2)
    assert sorted((r["id"], r["twin_order"]) for r in api.get(URL).json()) == [(first["id"], 1), (second["id"], 2)]


def test_each_twin_has_its_own_schedule_and_visits(api, session) -> None:
    first, second = add_twin(api, 1), add_twin(api, 2, delivery_place="home")
    assert [v["visit_day"] for v in first["visits"]][:2] == [3, 7]
    assert [v["visit_day"] for v in second["visits"]][:2] == [1, 3]
    session.add(Visit(household_id=first["id"], visit_day=3, status="saved", asha_id=1))
    session.commit()
    states = {i: api.get(f"{URL}/{i}").json()["visits"] for i in (first["id"], second["id"])}
    assert states[first["id"]][0]["state"] == "done"
    assert all(v["state"] != "done" for v in states[second["id"]])


@pytest.mark.parametrize("third", [twin(1), twin(2), baby()])
def test_a_third_baby_for_that_mother_and_date_is_refused(api, session, third) -> None:
    first = add_twin(api, 1)
    add_twin(api, 2)
    response = api.post(URL, json=third)
    assert response.status_code == 409
    assert response.json()["detail"] == {"problem": "duplicate_baby", "household_id": first["id"]}
    assert len(session.exec(select(Household)).all()) == 2


def test_without_the_twin_tick_the_second_is_a_duplicate_as_before(api) -> None:
    add_twin(api, 1)
    assert api.post(URL, json=baby()).status_code == 409


def test_a_twin_needs_first_or_second(api, session) -> None:
    assert ("twin_order", "required") in problems(api.post(URL, json=baby(twin=True)))
    assert ("twin_order", "not_a_twin") in problems(api.post(URL, json=baby(twin_order=1)))
    assert session.exec(select(Household)).all() == []


@pytest.mark.parametrize("bad", [{"twin": True, "twin_order": 3}, {"twin": True, "twin_order": 0}, {"twin": "yes"}])
def test_bad_twin_values_are_422(api, bad) -> None:
    assert api.post(URL, json=baby() | bad).status_code == 422


def test_the_two_twins_cannot_both_be_first(api) -> None:
    add_twin(api, 1)
    assert ("twin_order", "taken") in problems(api.post(URL, json=twin(1)))


@pytest.mark.parametrize(("first_name", "second_name"), [("गुड़िया", "गुड़िया"), ("Munni", " munni ।")])
def test_twin_names_must_differ_when_both_are_given(api, first_name, second_name) -> None:
    add_twin(api, 1, baby_name=first_name)
    assert ("baby_name", "twin_same_name") in problems(api.post(URL, json=twin(2, baby_name=second_name)))


@pytest.mark.parametrize(("first_name", "second_name"), [("", ""), ("गुड़िया", ""), ("", "गुड़िया")])
def test_a_missing_name_is_fine(api, first_name, second_name) -> None:
    add_twin(api, 1, baby_name=first_name)
    add_twin(api, 2, baby_name=second_name)


def test_an_edit_cannot_give_the_twins_one_name(api) -> None:
    first = add_twin(api, 1, baby_name="गुड़िया")
    second = add_twin(api, 2, baby_name="मुन्नी")
    assert ("baby_name", "twin_same_name") in problems(edit(api, second, baby_name="गुड़िया"))
    assert edit(api, second, baby_name="छोटी").status_code == 200
    assert edit(api, first, family_note="नोट").status_code == 200


@pytest.mark.parametrize(("order", "other"), [(1, 2), (2, 1)])
def test_a_first_baby_added_without_the_tick_gets_the_other_number(api, session, order, other) -> None:
    first = register(api)
    second = add_twin(api, order)
    assert api.get(f"{URL}/{first['id']}").json()["twin_order"] == other
    marked = [r for r in audit_rows(session) if r[0] == "baby_marked_twin"]
    assert [(r[1], r[2], r[3]["changes"], r[3]["because_of"]) for r in marked] == [
        (1, first["id"], {"twin_order": {"old": None, "new": other}}, second["id"])]


def test_a_refused_second_twin_changes_nothing(api, session) -> None:
    first = register(api, baby_name="गुड़िया")
    problems(api.post(URL, json=twin(2, baby_name="गुड़िया")))
    assert api.get(f"{URL}/{first['id']}").json()["twin_order"] is None
    assert [r[0] for r in audit_rows(session)] == ["baby_registered"]


def test_registration_audit_holds_the_twin_number(api, session) -> None:
    add_twin(api, 2)
    assert audit_rows(session)[0][3]["baby"]["twin_order"] == 2


def test_a_correction_can_move_a_baby_next_to_its_twin(api) -> None:
    first = add_twin(api, 1)
    wrong = (TODAY - timedelta(days=4)).isoformat()  # date typed wrong; she picks the same mother
    second = add_twin(api, 2, birth_date=wrong, mother_id=first["mother_id"])
    assert correct(api, second, birth_date=first["birth_date"]).status_code == 200


def test_the_saved_visit_and_output_say_which_twin(api, session) -> None:
    from app.schemas import SavedVisit, VisitOutput

    assert "twin_order" in SavedVisit.model_fields and "twin_order" in VisitOutput.model_fields


def test_another_ashas_babies_never_count_as_twins(api, session) -> None:
    register(api)
    other_asha(session)
    add_twin(api, 1)
    assert [r[0] for r in audit_rows(session)] == ["baby_registered", "baby_registered"]
