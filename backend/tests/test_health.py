"""Aşama 0: uygulama iskeleti ve sağlık kontrolü testleri."""

from fastapi.testclient import TestClient


def test_health_returns_ok(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_is_open_to_lan(lan_client: TestClient) -> None:
    # Ekip kararı: /health LAN'dan da açıktır (Pi bağlantı kontrolü için).
    response = lan_client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_does_not_require_device_key(lan_client: TestClient) -> None:
    response = lan_client.get("/api/v1/health", headers={"X-Device-Key": "wrong"})

    assert response.status_code == 200


def test_health_rejects_post(client: TestClient) -> None:
    response = client.post("/api/v1/health")

    assert response.status_code == 405


def test_health_is_not_served_without_prefix(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 404


def test_unknown_api_path_returns_404_with_detail(client: TestClient) -> None:
    response = client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    assert "detail" in response.json()


def test_openapi_docs_are_available(client: TestClient) -> None:
    docs = client.get("/docs")
    schema = client.get("/openapi.json")

    assert docs.status_code == 200
    assert schema.status_code == 200
    assert "/api/v1/health" in schema.json()["paths"]
