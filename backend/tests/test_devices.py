"""Aşama 4: heartbeat ve cihaz listesi (PDF sayfa 8; docs/test-scenarios.md HB-01…HB-06, SEC-04).

Kural: son heartbeat 30 saniyeden eskiyse cihaz çevrim dışıdır; hiç heartbeat yoksa (null) da çevrim dışıdır.
"""

import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.database import open_connection
from backend.tests.conftest import DEVICE_HEADERS, FakeClock

HEARTBEAT = "/api/v1/devices/heartbeat"
DEVICES = "/api/v1/devices"


def heartbeat(client: TestClient, reader_mode: str = "MOCK", device_id: str = "GATE_01",
              headers: dict | None = None):
    return client.post(HEARTBEAT, json={"device_id": device_id, "reader_mode": reader_mode},
                       headers=DEVICE_HEADERS if headers is None else headers)


def gate(client: TestClient) -> dict:
    devices = client.get(DEVICES).json()
    assert len(devices) == 1
    return devices[0]


def test_device_without_heartbeat_is_offline(client: TestClient) -> None:  # HB-01
    response = client.get(DEVICES)

    assert response.status_code == 200
    assert response.json() == [{"id": "GATE_01", "name": "Ana giriş kapısı", "last_seen_at": None,
                                "reader_mode": "MOCK", "is_online": False}]


def test_heartbeat_returns_ok_and_marks_device_online(lan_client: TestClient, client: TestClient) -> None:  # HB-02
    response = heartbeat(lan_client)

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    device = gate(client)
    assert device["last_seen_at"] == "2026-12-02T10:00:00Z"
    assert device["is_online"] is True


def test_device_is_online_until_30_seconds(lan_client: TestClient, client: TestClient, clock: FakeClock) -> None:  # HB-03
    heartbeat(lan_client)

    clock.advance(seconds=29)
    assert gate(client)["is_online"] is True
    clock.advance(seconds=1)  # tam 30 sn: "30 saniyeden eski" değil
    assert gate(client)["is_online"] is True


def test_device_is_offline_after_30_seconds(lan_client: TestClient, client: TestClient, clock: FakeClock) -> None:  # HB-04
    heartbeat(lan_client)

    clock.advance(seconds=31)

    device = gate(client)
    assert device["is_online"] is False
    assert device["last_seen_at"] == "2026-12-02T10:00:00Z"


def test_new_heartbeat_brings_device_back_online(lan_client: TestClient, client: TestClient, clock: FakeClock) -> None:
    heartbeat(lan_client)
    clock.advance(minutes=5)
    assert gate(client)["is_online"] is False

    heartbeat(lan_client)

    device = gate(client)
    assert device["is_online"] is True
    assert device["last_seen_at"] == "2026-12-02T10:05:00Z"


def test_heartbeat_every_10_seconds_keeps_device_online(lan_client: TestClient, client: TestClient,
                                                        clock: FakeClock) -> None:
    for _ in range(6):
        heartbeat(lan_client)
        clock.advance(seconds=10)
        assert gate(client)["is_online"] is True


def test_heartbeat_updates_reader_mode(lan_client: TestClient, client: TestClient) -> None:  # HB-06
    heartbeat(lan_client, reader_mode="REAL")

    assert gate(client)["reader_mode"] == "REAL"


def test_heartbeat_uses_server_time_not_client_time(lan_client: TestClient, client: TestClient) -> None:
    lan_client.post(HEARTBEAT, json={"device_id": "GATE_01", "reader_mode": "MOCK",
                                     "last_seen_at": "1999-01-01T00:00:00Z"}, headers=DEVICE_HEADERS)

    assert gate(client)["last_seen_at"] == "2026-12-02T10:00:00Z"


@pytest.mark.parametrize("reader_mode", ["OTHER", "mock", "", None])
def test_invalid_reader_mode_returns_422(lan_client: TestClient, reader_mode) -> None:  # HB-05
    assert heartbeat(lan_client, reader_mode=reader_mode).status_code == 422


def test_heartbeat_with_wrong_key_returns_401(lan_client: TestClient, client: TestClient) -> None:
    response = heartbeat(lan_client, headers={"X-Device-Key": "wrong"})

    assert response.status_code == 401
    assert gate(client)["last_seen_at"] is None


def test_heartbeat_for_other_device_returns_401(lan_client: TestClient) -> None:
    assert heartbeat(lan_client, device_id="GATE_02").status_code == 401


def test_heartbeat_from_unregistered_device_returns_401(
    lan_client: TestClient, seeded_settings: Settings
) -> None:  # SEC-04
    with open_connection(seeded_settings.database_path) as conn:
        conn.execute("DELETE FROM devices WHERE id = 'GATE_01'")

    response = heartbeat(lan_client)

    assert response.status_code == 401
    with open_connection(seeded_settings.database_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM devices").fetchone()[0] == 0  # otomatik oluşturulmadı


def test_devices_list_is_staff_only(lan_client: TestClient) -> None:
    assert lan_client.get(DEVICES, headers=DEVICE_HEADERS).status_code == 403


def test_is_online_is_a_real_json_boolean(client: TestClient) -> None:
    assert type(gate(client)["is_online"]) is bool
