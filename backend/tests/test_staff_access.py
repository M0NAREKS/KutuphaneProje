"""Aşama 2: görevli uçlarının yalnız loopback'ten kabul edilmesi (SEC-05…SEC-08)."""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

STAFF_REQUESTS = [
    ("GET", "/api/v1/books", None),
    ("POST", "/api/v1/books", {"title": "T", "author": "A"}),
    ("PATCH", "/api/v1/books/1", {"title": "T"}),
    ("GET", "/api/v1/copies", None),
    ("POST", "/api/v1/copies", {"book_id": 1, "barcode": "BK0100"}),
    ("GET", "/api/v1/copies/by-barcode/BK0001", None),
    ("PATCH", "/api/v1/copies/2/rfid", {"rfid_epc": "E200000000000000000000AA"}),
    ("GET", "/api/v1/members", None),
    ("POST", "/api/v1/members", {"full_name": "A", "card_uid": "MEM0100", "is_active": True}),
    ("PATCH", "/api/v1/members/1", {"is_active": False}),
    ("GET", "/api/v1/members/by-card/MEM0001", None),
    ("GET", "/api/v1/loans", None),
    ("POST", "/api/v1/loans/borrow", {"member_id": 1, "copy_id": 2}),
    ("POST", "/api/v1/loans/return", {"copy_id": 1}),
    ("GET", "/api/v1/devices", None),
    ("GET", "/api/v1/gate/events", None),
    ("GET", "/api/v1/dashboard", None),
]


@pytest.mark.parametrize(("method", "path", "payload"), STAFF_REQUESTS)
def test_staff_endpoints_reject_lan_requests(
    lan_client: TestClient, method: str, path: str, payload: dict | None
) -> None:  # SEC-05
    response = lan_client.request(method, path, json=payload)

    assert response.status_code == 403
    assert isinstance(response.json()["detail"], str)


@pytest.mark.parametrize("host", ["127.0.0.1", "::1"])
def test_staff_endpoints_accept_loopback(make_client: Callable[[str], TestClient], host: str) -> None:  # SEC-06
    client = make_client(host)

    assert client.get("/api/v1/books").status_code == 200
    assert client.get("/api/v1/members").status_code == 200


def test_forwarded_header_is_not_trusted(lan_client: TestClient) -> None:  # SEC-08
    response = lan_client.get("/api/v1/books", headers={"X-Forwarded-For": "127.0.0.1"})

    assert response.status_code == 403


def test_lan_request_is_rejected_before_body_validation(lan_client: TestClient) -> None:
    # Yetkisiz istemciye doğrulama ayrıntısı sızdırılmaz: geçersiz gövdede de 403.
    response = lan_client.post("/api/v1/books", json={"title": ""})

    assert response.status_code == 403


def test_lan_write_attempt_does_not_change_data(lan_client: TestClient, client: TestClient) -> None:
    lan_client.patch("/api/v1/members/1", json={"is_active": False})
    lan_client.post("/api/v1/loans/return", json={"copy_id": 1})

    assert client.get("/api/v1/members/by-card/MEM0001").json()["is_active"] is True
    assert client.get("/api/v1/copies/by-barcode/BK0001").json()["is_borrowed"] is True


def test_health_stays_open_to_lan(lan_client: TestClient) -> None:  # SEC-07
    assert lan_client.get("/api/v1/health").status_code == 200
