from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.web import serve_app


def client(tmp_path) -> TestClient:
    build = tmp_path / "dist"
    build.mkdir()
    (build / "index.html").write_text("the app")
    (build / "logo.png").write_text("logo")
    (tmp_path / "private.txt").write_text("private")
    app = FastAPI()
    app.get("/api/health")(lambda: {"status": "ok"})
    serve_app(app, build)
    return TestClient(app)


def test_it_serves_the_app_its_files_and_its_pages(tmp_path) -> None:
    web = client(tmp_path)
    assert web.get("/").text == "the app"
    assert web.head("/").status_code == 200
    assert web.get("/baby/3").text == "the app"
    assert web.get("/logo.png").text == "logo"


def test_the_api_keeps_its_own_answers(tmp_path) -> None:
    web = client(tmp_path)
    assert web.get("/api/health").json() == {"status": "ok"}
    assert web.get("/api/nothing").status_code == 404


def test_nothing_outside_the_build_is_served(tmp_path) -> None:
    web = client(tmp_path)
    for path in ("/%2e%2e/private.txt", "/..%2fprivate.txt"):
        assert web.get(path).text != "private"


def test_with_no_build_it_adds_nothing(tmp_path) -> None:
    app = FastAPI()
    serve_app(app, tmp_path / "missing")
    assert TestClient(app).get("/").status_code == 404
