"""Aşama 4: GET /api/v1/dashboard (değerler her istekte veritabanından hesaplanır; EV-11, HB-07)."""

from fastapi.testclient import TestClient

from backend.tests.conftest import DEVICE_HEADERS, FakeClock
from backend.tests.test_gate_events import make_event

DASHBOARD = "/api/v1/dashboard"


def test_dashboard_after_seed(client: TestClient) -> None:
    response = client.get(DASHBOARD)

    assert response.status_code == 200
    assert response.json() == {
        "total_copies": 4, "active_loans": 1, "active_members": 2,
        "denied_events": 0, "online_devices": 0, "total_devices": 1,
    }


def test_dashboard_reflects_changes(client: TestClient, lan_client: TestClient, clock: FakeClock) -> None:
    client.post("/api/v1/copies", json={"book_id": 1, "barcode": "BK0005"})
    client.post("/api/v1/loans/borrow", json={"member_id": 2, "copy_id": 2})
    client.patch("/api/v1/members/1", json={"is_active": False})
    for index, decision in enumerate(["DENY", "ALLOW", "DENY", "REVIEW", "ERROR"]):
        lan_client.post("/api/v1/gate/events", json=make_event(index, decision), headers=DEVICE_HEADERS)
    lan_client.post("/api/v1/devices/heartbeat", json={"device_id": "GATE_01", "reader_mode": "MOCK"},
                    headers=DEVICE_HEADERS)

    assert client.get(DASHBOARD).json() == {
        "total_copies": 5, "active_loans": 2, "active_members": 1,
        "denied_events": 2, "online_devices": 1, "total_devices": 1,
    }

    clock.advance(seconds=31)
    assert client.get(DASHBOARD).json()["online_devices"] == 0

    client.post("/api/v1/loans/return", json={"copy_id": 1})
    assert client.get(DASHBOARD).json()["active_loans"] == 1


def test_dashboard_is_staff_only(lan_client: TestClient) -> None:
    assert lan_client.get(DASHBOARD).status_code == 403
