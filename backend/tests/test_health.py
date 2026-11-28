from fastapi.testclient import TestClient

from app.main import app


def test_health_returns_ok() -> None:
    # No `with` block: lifespan (table creation) is not needed for the health check.
    client = TestClient(app)
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_tests_never_use_the_real_database() -> None:
    from app.db import engine, get_session

    session = next(get_session())
    assert str(session.get_bind().url) == "sqlite://"  # in memory
