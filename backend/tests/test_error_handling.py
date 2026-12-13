"""Aşama 5: beklenmeyen hatalar 500 + {"detail": ...} döner, ayrıntı sızdırılmaz."""

from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.config import Settings, get_settings, load_settings
from backend.app.main import create_app


def test_unexpected_error_returns_json_500_without_details(seeded_settings: Settings) -> None:
    app = create_app(frontend_dir=None)

    @app.get("/api/v1/test-boom")
    def boom() -> None:
        raise RuntimeError("database password is hunter2")

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/api/v1/test-boom")

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    assert "hunter2" not in response.text


def test_database_without_schema_returns_json_500(test_env_file: Path, tmp_path: Path) -> None:
    # init_db çalıştırılmamış boş bir veritabanı: istek çökmeden 500 ve detail döner.
    empty_env = tmp_path / "empty.env"
    empty_env.write_text(
        test_env_file.read_text(encoding="utf-8").replace("test_library.db", "empty.db"), encoding="utf-8"
    )
    settings = load_settings(empty_env)
    app = create_app(frontend_dir=None)
    app.dependency_overrides[get_settings] = lambda: settings

    with TestClient(app, base_url="http://127.0.0.1", raise_server_exceptions=False,
                    client=("127.0.0.1", 50000)) as client:
        response = client.get("/api/v1/books")

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}


def test_known_errors_keep_their_status_codes(client: TestClient) -> None:
    assert client.get("/api/v1/copies/by-barcode/NOPE").status_code == 404
    assert client.post("/api/v1/loans/borrow", json={"member_id": 3, "copy_id": 2}).status_code == 400
    assert client.post("/api/v1/loans/return", json={"copy_id": 2}).status_code == 409
    assert client.post("/api/v1/books", json={}).status_code == 422
