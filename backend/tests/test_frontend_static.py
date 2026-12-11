"""Aşama 5: frontend'in aynı origin'den statik sunulması (DB-07).

Gerçek frontend/ klasörüne (3. kişinin alanı) dokunulmaz; testler geçici bir klasör kullanır.
"""

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.config import BACKEND_DIR, DEFAULT_FRONTEND_DIR, Settings, get_settings
from backend.app.dependencies import get_now
from backend.app.main import create_app
from backend.tests.conftest import LAN_CLIENT, LOOPBACK_CLIENT, FakeClock

INDEX_HTML = "<!doctype html><html><head><title>Kutuphane Paneli</title></head><body>panel</body></html>"


@pytest.fixture
def frontend_dir(tmp_path: Path) -> Path:
    directory = tmp_path / "frontend_site"
    directory.mkdir()
    (directory / "index.html").write_text(INDEX_HTML, encoding="utf-8")
    (directory / "app.js").write_text("console.log('panel');", encoding="utf-8")
    return directory


@pytest.fixture
def app_client(seeded_settings: Settings, clock: FakeClock) -> Iterator[Callable[..., TestClient]]:
    clients: list[TestClient] = []

    def factory(frontend: Path | None, client_address: tuple[str, int] = LOOPBACK_CLIENT) -> TestClient:
        app = create_app(frontend_dir=frontend)
        app.dependency_overrides[get_settings] = lambda: seeded_settings
        app.dependency_overrides[get_now] = lambda: clock.now
        test_client = TestClient(app, base_url="http://127.0.0.1", client=client_address)
        clients.append(test_client)
        return test_client

    yield factory
    for test_client in clients:
        test_client.close()


def test_default_frontend_dir_is_repo_frontend_folder() -> None:
    assert DEFAULT_FRONTEND_DIR == BACKEND_DIR.parent / "frontend"


def test_root_serves_index_html(app_client, frontend_dir: Path) -> None:
    client = app_client(frontend_dir)

    response = client.get("/")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert response.text == INDEX_HTML


def test_static_files_are_served(app_client, frontend_dir: Path) -> None:
    client = app_client(frontend_dir)

    assert client.get("/index.html").text == INDEX_HTML
    response = client.get("/app.js")
    assert response.status_code == 200
    assert "panel" in response.text


def test_missing_static_file_returns_404(app_client, frontend_dir: Path) -> None:
    assert app_client(frontend_dir).get("/missing.js").status_code == 404


def test_api_routes_still_work_with_frontend(app_client, frontend_dir: Path) -> None:
    client = app_client(frontend_dir)

    assert client.get("/api/v1/health").json() == {"status": "ok"}
    books = client.get("/api/v1/books")
    assert books.status_code == 200
    assert len(books.json()) == 4
    assert client.post("/api/v1/loans/borrow", json={"member_id": 1, "copy_id": 2}).status_code == 201
    assert client.get("/docs").status_code == 200


def test_frontend_files_cannot_shadow_api_paths(app_client, frontend_dir: Path) -> None:
    shadow = frontend_dir / "api" / "v1"
    shadow.mkdir(parents=True)
    (shadow / "health").write_text("shadow", encoding="utf-8")
    (shadow / "books").write_text("shadow", encoding="utf-8")
    client = app_client(frontend_dir)

    assert client.get("/api/v1/health").json() == {"status": "ok"}
    assert isinstance(client.get("/api/v1/books").json(), list)


def test_unknown_api_path_returns_json_404_with_frontend(app_client, frontend_dir: Path) -> None:
    response = app_client(frontend_dir).get("/api/v1/does-not-exist")

    assert response.status_code == 404
    assert "detail" in response.json()


def test_frontend_cannot_serve_files_from_api_namespace(app_client, frontend_dir: Path) -> None:
    shadow = frontend_dir / "api" / "v1" / "gate"
    shadow.mkdir(parents=True)
    (shadow / "verify").write_text("shadow", encoding="utf-8")
    (shadow / "unregistered").write_text("shadow", encoding="utf-8")
    client = app_client(frontend_dir)

    method_mismatch = client.get("/api/v1/gate/verify")
    assert method_mismatch.status_code == 405
    assert method_mismatch.headers["allow"] == "POST"
    assert client.get("/api/v1/gate/unregistered").status_code == 404


def test_files_outside_frontend_dir_are_not_served(app_client, frontend_dir: Path) -> None:
    (frontend_dir.parent / "secret.txt").write_text("top-secret", encoding="utf-8")
    client = app_client(frontend_dir)

    response = client.get("/%2e%2e/secret.txt")

    assert response.status_code == 404
    assert "top-secret" not in response.text


def test_staff_api_stays_loopback_only_with_frontend(app_client, frontend_dir: Path) -> None:
    client = app_client(frontend_dir, LAN_CLIENT)

    assert client.get("/api/v1/books").status_code == 403
    assert client.get("/api/v1/health").status_code == 200


def test_missing_frontend_dir_does_not_crash(app_client, tmp_path: Path) -> None:
    client = app_client(tmp_path / "does-not-exist")

    assert client.get("/api/v1/health").json() == {"status": "ok"}
    assert client.get("/").status_code == 404


def test_frontend_path_that_is_a_file_does_not_crash(app_client, tmp_path: Path) -> None:
    not_a_dir = tmp_path / "frontend"
    not_a_dir.write_text("not a directory", encoding="utf-8")

    client = app_client(not_a_dir)

    assert client.get("/api/v1/health").status_code == 200
    assert client.get("/").status_code == 404


def test_frontend_can_be_disabled(app_client) -> None:
    client = app_client(None)

    assert client.get("/api/v1/health").status_code == 200
    assert client.get("/").status_code == 404
