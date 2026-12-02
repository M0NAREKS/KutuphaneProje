"""Aşama 5: veri sunucu yeniden başlatıldığında korunur (DB-06).

Gerçek bir uvicorn süreci geçici veritabanıyla başlatılır, veri yazılır, süreç zorla sonlandırılır
(Windows'ta TerminateProcess: düzgün kapanma şansı verilmez) ve yeniden başlatılır.
"""

import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import httpx

from backend.app.config import Settings
from backend.tests.conftest import DEVICE_HEADERS

REPO_ROOT = Path(__file__).resolve().parents[2]
STARTUP_TIMEOUT_SECONDS = 20

EVENT = {
    "event_id": "7d9f0c1e-2a3b-4c5d-8e6f-778899aabbcc",
    "device_id": "GATE_01",
    "rfid_tags": ["E20000000000000000000002"],
    "decision": "DENY", "reason": None,
    "results": [{"rfid_epc": "E20000000000000000000002", "copy_id": 2, "book_title": "1984",
                 "decision": "DENY", "reason": "NOT_BORROWED"}],
    "observed_at": "2026-12-02T09:00:00Z",
}


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@contextmanager
def running_server(env_file: Path, port: int, log_file: Path) -> Iterator[httpx.Client]:
    with log_file.open("ab") as log:
        process = subprocess.Popen(
            [sys.executable, "-m", "backend.tests.server_runner", "--env-file", str(env_file), "--port", str(port)],
            cwd=REPO_ROOT, stdout=log, stderr=subprocess.STDOUT,
        )
        try:
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=5) as client:
                deadline = time.monotonic() + STARTUP_TIMEOUT_SECONDS
                while True:
                    try:
                        if client.get("/api/v1/health").status_code == 200:
                            break
                    except httpx.TransportError:
                        pass
                    if process.poll() is not None or time.monotonic() > deadline:
                        raise RuntimeError(f"Server did not start, see {log_file}")
                    time.sleep(0.1)
                yield client
        finally:
            process.kill()
            process.wait(timeout=10)


def test_data_survives_server_restart(test_env_file: Path, seeded_settings: Settings, tmp_path: Path) -> None:
    port = _free_port()
    log_file = tmp_path / "server.log"

    with running_server(test_env_file, port, log_file) as api:
        assert api.post("/api/v1/books", json={"title": "Kalıcı Kitap", "author": "Yazar"}).status_code == 201
        assert api.patch("/api/v1/members/3", json={"is_active": True}).status_code == 200
        assert api.post("/api/v1/loans/borrow", json={"member_id": 3, "copy_id": 2}).status_code == 201
        assert api.post("/api/v1/loans/return", json={"copy_id": 1}).status_code == 200
        assert api.post("/api/v1/gate/events", json=EVENT, headers=DEVICE_HEADERS).status_code == 201
        heartbeat = {"device_id": "GATE_01", "reader_mode": "REAL"}
        assert api.post("/api/v1/devices/heartbeat", json=heartbeat, headers=DEVICE_HEADERS).status_code == 200
        before = {path: api.get(path).json()
                  for path in ("/api/v1/books", "/api/v1/members", "/api/v1/loans", "/api/v1/gate/events")}
    # Süreç burada zorla sonlandırıldı.

    with running_server(test_env_file, port, log_file) as api:
        after = {path: api.get(path).json() for path in before}
        assert after == before
        assert any(book["title"] == "Kalıcı Kitap" for book in after["/api/v1/books"])

        device = api.get("/api/v1/devices").json()[0]
        assert device["reader_mode"] == "REAL"
        assert device["last_seen_at"] is not None

        verify = api.post("/api/v1/gate/verify", headers=DEVICE_HEADERS, json={
            "device_id": "GATE_01", "request_id": "11111111-2222-4333-8444-555555555555",
            "rfid_tags": ["E20000000000000000000001", "E20000000000000000000002"],
        }).json()
        assert [(r["copy_id"], r["decision"]) for r in verify["results"]] == [(1, "DENY"), (2, "ALLOW")]

        # Yeniden başlatmadan önce kaydedilen olay hâlâ duplicate olarak tanınır.
        duplicate = api.post("/api/v1/gate/events", json=EVENT, headers=DEVICE_HEADERS)
        assert duplicate.status_code == 200
        assert duplicate.json() == {"saved": True, "duplicate": True}
