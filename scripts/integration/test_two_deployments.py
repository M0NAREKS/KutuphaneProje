"""Exercise independently staged staff and gate runtimes with real HTTP and SQLite."""

import json
import os
import secrets
import shutil
import socket
import sqlite3
import ssl
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from pathlib import Path
from threading import Barrier

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[2]
TAG_1 = "E20000000000000000000001"
TAG_2 = "E20000000000000000000002"
UNKNOWN = "00FF"


def eventually(read_value, ready=bool, *, timeout=12):
    deadline = time.monotonic() + timeout
    while True:
        value = read_value()
        if ready(value):
            return value
        if time.monotonic() >= deadline:
            pytest.fail(f"Condition not reached in {timeout}s. Last value: {value!r}")
        time.sleep(0.05)


def unused_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def make_test_certificate(directory):
    cert = directory / "local.pem"
    key = directory / "local.key"
    subprocess.run([
        "openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1", "-sha256",
        "-subj", "/CN=Smart Library test TLS", "-addext", "subjectAltName=IP:127.0.0.1",
        "-keyout", str(key), "-out", str(cert),
    ], check=True, capture_output=True, timeout=15)
    return cert, key


@pytest.fixture
def staff_password():
    return secrets.token_urlsafe(32)


@pytest.fixture
def deployments(tmp_path, request, staff_password):
    secure = getattr(request, "param", False)
    gate_python = Path(os.environ["GATE_PYTHON"]).absolute()
    staff, gate = tmp_path / "staff", tmp_path / "gate"
    ignore = shutil.ignore_patterns(".env", "__pycache__", ".pytest_cache", "*.db*", "logs", "tests")
    for component in ("backend", "frontend"):
        shutil.copytree(ROOT / component, staff / component, ignore=ignore)
    shutil.copytree(ROOT / "gate_controller", gate / "gate_controller", ignore=ignore)
    port = unused_port()
    scheme = "https" if secure else "http"
    base = f"{scheme}://127.0.0.1:{port}"
    mode = "secure" if secure else "development"
    key = secrets.token_hex(32)
    settings_file = staff / "backend/.env"
    settings_file.write_text(f"STAFF_AUTH_MODE={mode}\nDEVICE_ID=GATE_01\nDEVICE_API_KEY={key}\n")
    settings_file.chmod(0o600)
    queue = gate / "events.sqlite3"
    gate_env = {
        "DEVICE_ID": "GATE_01",
        "DEVICE_API_KEY": key,
        "API_BASE_URL": base,
        "READER_MODE": "MOCK",
        "HTTP_TIMEOUT_SECONDS": "1",
        "HEARTBEAT_INTERVAL_SECONDS": "0.2",
        "EVENT_RETRY_INTERVAL_SECONDS": "0.2",
        "TAG_ABSENCE_RESET_SECONDS": "0.2",
        "GREEN_LED_DURATION_SECONDS": "0.01",
        "RED_LED_DURATION_SECONDS": "0.01",
        "BUZZER_DURATION_SECONDS": "0.01",
        "EVENT_QUEUE_PATH": str(queue),
        "LOG_PATH": str(gate / "gate.log"),
        "STATUS_PATH": str(gate / "status.json"),
        "OUTPUT_MODE": "MOCK",
    }
    tls_args = []
    tls_context = True
    if secure:
        certificate, private_key = make_test_certificate(staff)
        gate_ca = gate / "server-ca.pem"
        shutil.copyfile(certificate, gate_ca)
        gate_env["TLS_CA_FILE"] = str(gate_ca)
        tls_args = ["--ssl-certfile", str(certificate), "--ssl-keyfile", str(private_key)]
        tls_context = ssl.create_default_context(cafile=str(certificate))
    gate_settings = gate / "gate_controller/.env"
    gate_settings.write_text(
        "".join(f"{name}={value}\n" for name, value in gate_env.items())
    )
    gate_settings.chmod(0o600)
    process_env = {
        name: value for name, value in os.environ.items()
        if name not in gate_env and name not in {"PYTHONPATH", "DATABASE_PATH", "TLS_CA_FILE"}
    }
    subprocess.run([sys.executable, "-m", "backend.scripts.seed_db"], cwd=staff,
                   env=process_env, check=True, timeout=30)
    if secure:
        subprocess.run([sys.executable, "-c", (
            "from backend.app.config import get_settings; "
            "from backend.app.staff_auth import provision_staff; "
            "provision_staff(get_settings().database_path, 'keeper', input())"
        )], input=staff_password + "\n", text=True, cwd=staff, env=process_env, check=True, timeout=15)

    @contextmanager
    def start(command, cwd, *, interactive=False):
        log_path = cwd / "process.log"
        with log_path.open("wb") as log, subprocess.Popen(
            command, cwd=cwd, env=process_env, stdout=log, stderr=subprocess.STDOUT,
            stdin=subprocess.PIPE if interactive else subprocess.DEVNULL, text=True,
        ) as process:
            try:
                yield process
            except BaseException:
                print(log_path.read_text(errors="replace"))
                raise
            finally:
                if interactive:
                    process.stdin.close()
                elif process.poll() is None:
                    process.terminate()
                try:
                    process.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
                    pytest.fail(f"Process did not stop. {log_path.read_text(errors='replace')}")
                if interactive:
                    assert process.returncode == 0, log_path.read_text(errors="replace")

    with httpx.Client(base_url=base, timeout=2, trust_env=False, verify=tls_context,
                      limits=httpx.Limits(max_keepalive_connections=0)) as client:
        @contextmanager
        def server():
            command = [sys.executable, "-m", "uvicorn", "backend.app.main:app",
                       "--host", "127.0.0.1", "--port", str(port), "--no-proxy-headers", "--no-access-log",
                       "--timeout-graceful-shutdown", "5",
                       *tls_args]
            with start(command, staff) as process:
                def health():
                    assert process.poll() is None, "Staff process exited during startup"
                    try:
                        return client.get("/api/v1/health").json()
                    except httpx.TransportError:
                        return None
                eventually(health, lambda value: value == {"status": "ok"})
                yield

        def controller():
            return start([str(gate_python), "-m", "gate_controller.main", "--mode", "mock"],
                         gate, interactive=True)

        yield client, server, controller, queue, {"X-Device-Key": key}


def get_json(client, path):
    response = client.get(f"/api/v1/{path}")
    response.raise_for_status()
    return response.json()


def scan(process, *tags):
    process.stdin.write(",".join(tags) + "\n")
    process.stdin.flush()


def assert_event(client, tags, decision):
    def matching_event():
        return next((event for event in get_json(client, "gate/events")
                     if event["rfid_tags"] == tags and event["decision"] == decision), None)
    return eventually(matching_event)


def test_live_gate_decisions_and_event_idempotency(deployments):
    client, server, controller, _, headers = deployments
    with server():
        assert client.get("/").status_code == 200
        assert get_json(client, "devices")[0]["is_online"] is False
        path = "/api/v1/devices/heartbeat"
        payload = {"device_id": "GATE_01", "reader_mode": "MOCK"}
        assert client.post(path, json=payload).status_code == 401
        assert client.post(path, headers=headers,
                           json={**payload, "device_id": "WRONG"}).status_code == 401
        with controller() as gate:
            eventually(lambda: get_json(client, "devices")[0]["is_online"])
            scan(gate, TAG_1.lower(), TAG_1)
            assert_event(client, [TAG_1], "ALLOW")
            scan(gate, TAG_1, TAG_2, UNKNOWN)
            deny = assert_event(client, [TAG_1, TAG_2, UNKNOWN], "DENY")
            assert [(result["rfid_epc"], result["decision"]) for result in deny["results"]] == [
                (TAG_1, "ALLOW"), (TAG_2, "DENY"), (UNKNOWN, "REVIEW")
            ]
            scan(gate, UNKNOWN)
            assert_event(client, [UNKNOWN], "REVIEW")

            response = client.post("/api/v1/loans/borrow", json={"copy_id": 2, "member_id": 1})
            assert response.status_code == 201, response.text
            scan(gate, TAG_1, TAG_2)
            assert_event(client, [TAG_1, TAG_2], "ALLOW")

            response = client.post("/api/v1/loans/return", json={"copy_id": 1})
            assert response.status_code == 200, response.text
            scan(gate, TAG_1)
            assert_event(client, [TAG_1], "DENY")

        payload = {name: value for name, value in deny.items() if name != "received_at"}
        path = "/api/v1/gate/events"
        response = client.post(path, json=payload, headers=headers)
        assert response.status_code == 200, response.text
        assert response.json() == {"saved": True, "duplicate": True}
        response = client.post(path, json={**payload, "rfid_tags": [TAG_2]}, headers=headers)
        assert response.status_code == 409, response.text
        assert len(get_json(client, "gate/events")) == 5
        eventually(lambda: get_json(client, "devices")[0]["is_online"],
                   lambda online: online is False, timeout=35)


def queued_events(queue):
    if not queue.is_file():
        return []
    with closing(sqlite3.connect(queue)) as conn:
        if not conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='pending_events'"
        ).fetchone():
            return []
        return [json.loads(row[0]) for row in conn.execute("SELECT payload FROM pending_events")]


def test_offline_event_survives_gate_and_staff_restart(deployments):
    client, server, controller, queue, _ = deployments

    with controller() as gate:
        with server():
            eventually(lambda: get_json(client, "devices")[0]["is_online"])
            last_seen = get_json(client, "devices")[0]["last_seen_at"]
            response = client.post("/api/v1/loans/borrow", json={"copy_id": 2, "member_id": 1})
            assert response.status_code == 201, response.text
            loan = response.json()
        scan(gate, TAG_2)
        pending, = eventually(lambda: queued_events(queue))
        assert pending["decision"] == "ERROR"
        assert pending["reason"] == "API_UNAVAILABLE"
        assert pending["results"] == []
        status_path = queue.with_name("status.json")
        report = eventually(
            lambda: json.loads(status_path.read_text()),
            lambda item: item["health"]["heartbeat"] == "unavailable" and item["health"]["pending"] == 1,
        )
        assert report["health"]["backend"] == "disconnected"
        assert report["health"]["queue"] == "degraded"

    assert queued_events(queue) == [pending]
    with server(), controller() as gate:
        error = assert_event(client, [TAG_2], "ERROR")
        assert error["event_id"] == pending["event_id"]
        assert error["reason"] == "API_UNAVAILABLE"
        assert error["observed_at"] == pending["observed_at"]
        eventually(lambda: queued_events(queue), lambda events: events == [])
        assert any(item["id"] == loan["id"] and item["returned_at"] is None
                   for item in get_json(client, "loans"))
        scan(gate, TAG_2)
        assert_event(client, [TAG_2], "ALLOW")
        assert len(get_json(client, "gate/events")) == 2
        device = eventually(lambda: get_json(client, "devices")[0],
                            lambda value: value["last_seen_at"] > last_seen)
        assert device["is_online"] is True


def test_concurrent_staff_requests_can_borrow_a_copy_only_once(deployments):
    client, server, _, _, _ = deployments
    ready = Barrier(2, timeout=5)

    def borrow(member_id):
        ready.wait()
        return client.post("/api/v1/loans/borrow", json={"member_id": member_id, "copy_id": 2})

    with server(), ThreadPoolExecutor(2) as borrowers:
        responses = list(borrowers.map(borrow, (1, 2)))
        assert sorted(response.status_code for response in responses) == [201, 409]
        winner = next(response.json() for response in responses if response.status_code == 201)
        active = [loan for loan in get_json(client, "loans")
                  if loan["copy_id"] == 2 and loan["returned_at"] is None]
        assert [loan["id"] for loan in active] == [winner["id"]]


@pytest.mark.parametrize("deployments", [True], indirect=True, ids=["trusted-tls"])
def test_secure_deployments_preserve_session_and_verify_gate_over_tls(deployments, staff_password):
    client, server, controller, _, headers = deployments
    with server():
        assert client.get("/api/v1/books").status_code == 401
        signed_in = client.post("/api/v1/auth/login", json={"username": "keeper", "password": staff_password})
        assert signed_in.status_code == 200
        assert signed_in.json()["authenticated"] is True
        csrf = {"X-CSRF-Token": signed_in.json()["csrf_token"]}
        assert client.post("/api/v1/loans/borrow", json={"copy_id": 2, "member_id": 1}).status_code == 403
        assert client.post("/api/v1/devices/heartbeat", headers={**headers, "X-Device-Key": "wrong"},
                           json={"device_id": "GATE_01", "reader_mode": "MOCK"}).status_code == 401
        with controller() as gate:
            eventually(lambda: get_json(client, "devices")[0]["is_online"])
            reported = eventually(lambda: get_json(client, "devices/health")[0],
                                  lambda value: value["state"] == "healthy")
            assert reported["health"]["output_mode"] == "mock"
            assert reported["health"]["pending"] == 0
            scan(gate, TAG_1)
            assert_event(client, [TAG_1], "ALLOW")

    with server():
        assert get_json(client, "auth/session")["authenticated"] is True
        assert_event(client, [TAG_1], "ALLOW")
        assert client.post("/api/v1/auth/logout", headers=csrf).status_code == 204
        assert client.get("/api/v1/books").status_code == 401
