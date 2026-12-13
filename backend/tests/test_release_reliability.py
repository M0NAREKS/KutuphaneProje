"""v0.1.1 için işlem, doğrulama ve veri erişimi regresyonları."""

import logging
import sqlite3
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from backend.app.database import open_connection, transaction
from backend.app.main import create_app
from backend.app.services.device_service import record_heartbeat
from backend.app.services.gate_service import verify
from backend.tests.conftest import DEVICE_HEADERS

REQUEST_ID = "426bcb27-89d7-43ad-a498-4b77595beb99"


def test_commit_failure_rolls_back_before_reusing_connection(tmp_path):
    with open_connection(tmp_path / "release.db") as conn:
        conn.execute("CREATE TABLE parent(id INTEGER PRIMARY KEY)")
        conn.execute("CREATE TABLE child(parent_id REFERENCES parent(id) DEFERRABLE INITIALLY DEFERRED)")
        with pytest.raises(sqlite3.IntegrityError):
            with transaction(conn):
                conn.execute("INSERT INTO child VALUES (2)")
        assert not conn.in_transaction
        with transaction(conn):
            conn.execute("INSERT INTO parent VALUES (1)")
        assert conn.execute("SELECT COUNT(*) FROM child").fetchone()[0] == 0


def test_database_contention_is_retryable_without_duplicate_write(client, seeded_settings, monkeypatch):
    monkeypatch.setattr("backend.app.database.BUSY_TIMEOUT_MS", 10)
    payload = {"copy_id": 2, "member_id": 1}
    with open_connection(seeded_settings.database_path) as writer, transaction(writer):
        blocked = client.post("/api/v1/loans/borrow", json=payload)
        assert blocked.status_code == 503
        assert blocked.headers["retry-after"] == "1"
    assert client.post("/api/v1/loans/borrow", json=payload).status_code == 201
    assert client.post("/api/v1/loans/borrow", json=payload).status_code == 409


def test_delayed_heartbeat_does_not_overwrite_newer_status(seeded_settings):
    with open_connection(seeded_settings.database_path) as conn:
        newer = datetime(2026, 12, 11, 12, 15, 10, tzinfo=timezone.utc)
        older = newer.replace(second=0)
        record_heartbeat(conn, seeded_settings.device_id, "REAL", newer)
        record_heartbeat(conn, seeded_settings.device_id, "MOCK", older)
        row = conn.execute("SELECT last_seen_at, reader_mode FROM devices").fetchone()
        assert tuple(row) == ("2026-12-11T12:15:10Z", "REAL")


def test_gate_queries_copy_data_once_and_preserves_first_seen_order(seeded_settings):
    allowed = "E20000000000000000000001"
    denied = "E20000000000000000000002"
    tags = ["00FF", denied, allowed, denied]
    with open_connection(seeded_settings.database_path) as conn:
        trace = []
        conn.set_trace_callback(trace.append)
        answer = verify(conn, REQUEST_ID, tags)
    assert sum(sql.lstrip().startswith("SELECT") for sql in trace) == 1
    assert [row.rfid_epc for row in answer.results] == tags[:3]
    assert [row.decision for row in answer.results] == ["REVIEW", "DENY", "ALLOW"]
    assert answer.decision == "DENY"


@pytest.mark.parametrize(
    ("path", "method", "payload"),
    [
        ("/api/v1/loans/borrow", "POST", {"copy_id": 2**63, "member_id": 1}),
        ("/api/v1/loans/return", "POST", {"copy_id": 2**63}),
        ("/api/v1/copies", "POST", {"book_id": 2**63, "barcode": "HUGE"}),
        (f"/api/v1/books/{2**63}", "PATCH", {"title": "Huge"}),
        (f"/api/v1/members/{2**63}", "PATCH", {"full_name": "Huge"}),
        (f"/api/v1/copies/{2**63}/rfid", "PATCH", {"rfid_epc": "DEAD"}),
    ],
)
def test_sqlite_id_overflow_is_a_validation_error(client, path, method, payload):
    assert client.request(method, path, json=payload).status_code == 422


@pytest.mark.parametrize("tags", [["00FA"] * 257, ["A" * 257]])
def test_verify_rejects_out_of_range_batches(lan_client, tags):
    response = lan_client.post("/api/v1/gate/verify", headers=DEVICE_HEADERS, json={
        "device_id": "GATE_01", "request_id": REQUEST_ID, "rfid_tags": tags,
    })
    assert response.status_code == 422


def test_api_bounds_streaming_request_bodies(client):
    body = iter([b"x" * 131073, b"x" * 131073])
    response = client.post("/api/v1/books", content=body, headers={"Content-Type": "application/json"})
    assert response.status_code == 413
    assert "Content Too Large" in response.text


def test_error_log_omits_sensitive_values_from_urls_and_exceptions(caplog):
    app = create_app(frontend_dir=None)

    @app.get("/api/v1/test/{secret}")
    def endpoint(secret: str):
        raise RuntimeError(secret)

    with caplog.at_level(logging.ERROR, logger="backend"):
        with TestClient(app, raise_server_exceptions=False) as client:
            assert client.get("/api/v1/test/private-value?password=also-private").status_code == 500

    assert "RuntimeError" in caplog.text
    assert "/api/v1/test/{secret}" in caplog.text
    assert "private-value" not in caplog.text
    assert "also-private" not in caplog.text
