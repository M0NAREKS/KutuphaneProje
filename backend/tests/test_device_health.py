from backend.app.database import open_connection
from backend.tests.conftest import DEVICE_HEADERS

HEARTBEAT = "/api/v1/devices/heartbeat"
HEALTH = "/api/v1/devices/health"
SNAPSHOT = {
    "reader": "disconnected", "gpio": "healthy", "backend": "healthy",
    "heartbeat": "healthy", "queue": "degraded", "output_mode": "mock", "pending": 5, "failed": 1,
}


def test_device_health_preserves_existing_responses_and_hides_stale_reports(client, lan_client, clock):
    payload = {"device_id": "GATE_01", "reader_mode": "MOCK"}
    assert client.get(HEALTH).json() == [{"id": "GATE_01", "state": "disconnected", "health": None}]
    assert lan_client.post(HEARTBEAT, json={**payload, "health": SNAPSHOT},
                           headers=DEVICE_HEADERS).json() == {"ok": True}
    assert client.get(HEALTH).json() == [{"id": "GATE_01", "state": "degraded", "health": SNAPSHOT}]
    device, = client.get("/api/v1/devices").json()
    assert set(device) == {"id", "name", "last_seen_at", "reader_mode", "is_online"}
    assert lan_client.get(HEALTH, headers=DEVICE_HEADERS).status_code == 403

    clock.advance(seconds=31)
    assert client.get(HEALTH).json() == [{"id": "GATE_01", "state": "disconnected", "health": None}]
    assert lan_client.post(HEARTBEAT, json=payload, headers=DEVICE_HEADERS).status_code == 200
    assert client.get(HEALTH).json() == [{"id": "GATE_01", "state": "unknown", "health": None}]


def test_device_health_rejects_unstructured_metadata_and_does_not_accept_invalid_keys(client, lan_client):
    payload = {"device_id": "GATE_01", "reader_mode": "MOCK"}
    malformed = {
        **payload,
        "health": {**SNAPSHOT, "pending": -1, "credentials": "secret-test-value"},
    }
    invalid = lan_client.post(HEARTBEAT, json=malformed, headers=DEVICE_HEADERS)
    assert invalid.status_code == 422
    assert "secret-test-value" not in invalid.text
    assert lan_client.post(HEARTBEAT, json={**payload, "health": SNAPSHOT},
                           headers={"X-Device-Key": "wrong"}).status_code == 401
    assert client.get(HEALTH).json() == [{"id": "GATE_01", "state": "disconnected", "health": None}]


def test_older_heartbeat_cannot_replace_newer_health(client, lan_client, clock):
    payload = {"device_id": "GATE_01", "reader_mode": "MOCK"}
    healthy = {
        "reader": "healthy", "gpio": "healthy", "backend": "healthy", "heartbeat": "healthy",
        "queue": "healthy", "output_mode": "mock", "pending": 0, "failed": 0,
    }
    assert lan_client.post(HEARTBEAT, json={**payload, "health": healthy}, headers=DEVICE_HEADERS).status_code == 200
    clock.advance(seconds=-1)
    assert lan_client.post(HEARTBEAT, json={**payload, "health": SNAPSHOT}, headers=DEVICE_HEADERS).status_code == 200
    assert client.get(HEALTH).json() == [{"id": "GATE_01", "state": "healthy", "health": healthy}]


def test_unreadable_saved_health_is_isolated_from_device_list(client, lan_client, seeded_settings):
    payload = {"device_id": "GATE_01", "reader_mode": "MOCK", "health": SNAPSHOT}
    assert lan_client.post(HEARTBEAT, json=payload, headers=DEVICE_HEADERS).status_code == 200
    with open_connection(seeded_settings.database_path) as conn:
        conn.execute("UPDATE device_health SET health_json = ?", ("invalid-private-value",))
    response = client.get(HEALTH)
    assert response.status_code == 200
    assert response.json() == [{"id": "GATE_01", "state": "unavailable", "health": None}]
    assert "invalid-private-value" not in response.text
    assert client.get("/api/v1/devices").status_code == 200
