import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.routers.form import form_fields, get_rules

pytestmark = pytest.mark.usefixtures("signed_in")


def test_order_follows_copy_blocks_then_any_field_left_over(rules) -> None:
    rules["copy_blocks"] = [
        {"label": "One", "fields": ["cord", "baby_weight"]},
        {"label": "Two", "fields": ["feeding"]},
    ]
    assert [f.id for f in form_fields(rules, 14)] == [
        "cord", "baby_weight", "feeding", "baby_temperature", "baby_danger_signs", "mother_bleeding",
    ]


@pytest.mark.parametrize(("day", "required"), [(3, {"feeding", "cord", "baby_weight"}), (14, {"feeding", "cord"})])
def test_required_depends_on_the_visit_day(rules, day, required) -> None:
    rules["copy_blocks"] = []
    assert {f.id for f in form_fields(rules, day) if f.required} == required


def test_endpoint(rules) -> None:
    rules["copy_blocks"] = [{"label": "One", "fields": ["cord"]}]
    app.dependency_overrides[get_rules] = lambda: rules
    try:
        response = TestClient(app).get("/api/form", params={"visit_day": 14})
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 200
    assert response.json()[0] == {
        "id": "cord", "label": "Test cord", "label_hi": "", "kind": "text", "required": True, "unit": "",
        "yes_no": False,
    }


def test_real_rules_list_every_field_once() -> None:
    body = TestClient(app).get("/api/form", params={"visit_day": 3}).json()
    from app.schemas import FIELD_KEYS

    assert sorted(f["id"] for f in body) == sorted(FIELD_KEYS)


def test_unit_and_yes_no_come_from_the_rules(rules) -> None:
    rules["copy_blocks"] = []
    next(f for f in rules["fields"] if f["id"] == "baby_weight")["unit"] = "kg"
    by_id = {f.id: f for f in form_fields(rules, 14)}
    assert (by_id["baby_weight"].unit, by_id["cord"].unit) == ("kg", "")
    assert (by_id["mother_bleeding"].yes_no, by_id["cord"].yes_no) == (True, False)


def test_a_unit_must_be_text(rules) -> None:
    rules["fields"][0]["unit"] = 3
    with pytest.raises(ValueError, match="unit"):
        form_fields(rules, 14)


def test_visit_day_is_required() -> None:
    assert TestClient(app).get("/api/form").status_code == 422
