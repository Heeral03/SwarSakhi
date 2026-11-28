import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.llm_client import ExtractionError, RateLimited, get_llm_client

pytestmark = pytest.mark.usefixtures("signed_in")

URL = "/api/visits/extract"


@pytest.fixture
def api(fake_client):
    def _api(client):
        app.dependency_overrides[get_llm_client] = lambda: client
        return TestClient(app)

    yield _api
    app.dependency_overrides.clear()


def test_200(api, fake_client) -> None:
    response = api(fake_client({"cord": "naal sookhi hai"})).post(
        URL, json={"recap_text": "naal sookhi hai", "visit_day": 3}
    )
    assert response.status_code == 200
    body = response.json()
    cord = next(f for f in body["fields"] if f["id"] == "cord")
    assert (cord["status"], cord["value"], cord["quote"]) == ("verified_exact", "naal sookhi hai", "naal sookhi hai")
    assert set(cord) == {"id", "value", "quote", "display_text", "sentence_text", "polarity", "status", "reason", "warnings"}
    assert body["visit_day"] == 3
    assert body["gaps"]


def test_502(api, fake_client) -> None:
    client = fake_client(error=ExtractionError("internal detail"))
    response = api(client).post(URL, json={"recap_text": "naal sookhi hai", "visit_day": 3})
    assert response.status_code == 502
    assert response.json() == {"detail": "Could not read the recap. Please try again."}


def test_429(api, fake_client) -> None:
    client = fake_client(error=RateLimited(41.2))
    response = api(client).post(URL, json={"recap_text": "naal sookhi hai", "visit_day": 3})
    assert response.status_code == 429
    assert response.json() == {"detail": "Rate limit reached. Please wait 42 seconds."}
    assert response.headers["retry-after"] == "42"


@pytest.mark.parametrize(
    "body",
    [
        {"recap_text": "   ", "visit_day": 3},
        {"recap_text": "x" * 5001, "visit_day": 3},
        {"recap_text": "naal sookhi", "visit_day": 4},
        {"recap_text": "naal sookhi"},
    ],
    ids=["blank", "too-long", "not-a-visit-day", "no-visit-day"],
)
def test_bad_input_is_422_and_calls_nothing(api, fake_client, body) -> None:
    client = fake_client({})
    assert api(client).post(URL, json=body).status_code == 422
    assert client.calls == []


def test_browser_can_read_retry_after(api, fake_client) -> None:
    response = api(fake_client(error=RateLimited(5))).post(
        URL, json={"recap_text": "naal sookhi", "visit_day": 3}, headers={"Origin": "http://localhost:5173"}
    )
    assert "retry-after" in response.headers["access-control-expose-headers"].lower()
