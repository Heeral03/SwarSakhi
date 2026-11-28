import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.numbers import distinct_numbers, read_numbers

pytestmark = pytest.mark.usefixtures("signed_in")


@pytest.mark.parametrize(
    ("text", "numbers"),
    [
        ("2.9 kg", ["2.9"]),
        ("vajan २.९ किलो", ["2.9"]),
        ("2.5kg", ["2.5"]),
        ("2.8 nahi 3.2", ["2.8", "3.2"]),
        ("3.2 haan 3.20", ["3.2"]),
        ("98 point 6", ["98", "6"]),
        ("nahi liya", []),
        ("dhai kilo", []),
        ("", []),
    ],
)
def test_parse_endpoint_uses_the_backend_number_reader(text, numbers) -> None:
    response = TestClient(app).post("/api/numbers/parse", json={"text": text})
    assert response.status_code == 200
    assert response.json() == {"numbers": numbers, "checks": {n: [] for n in numbers}}
    assert distinct_numbers(read_numbers(text)) == numbers


def test_very_long_text_is_rejected() -> None:
    assert TestClient(app).post("/api/numbers/parse", json={"text": "1" * 501}).status_code == 422
