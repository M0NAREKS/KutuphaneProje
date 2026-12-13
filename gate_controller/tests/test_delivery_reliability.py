import logging
import os
import secrets
import signal
import sqlite3
import subprocess
import sys
import time
from contextlib import closing
from io import BytesIO, TextIOWrapper
from itertools import count
from threading import Event, Thread
from unittest.mock import MagicMock

import httpx
import pytest

from gate_controller.config import Config
from gate_controller.hardware.mock_output import MockOutput
from gate_controller.main import run_read_loop, setup_logging
from gate_controller.readers.mock_reader import MockReader
from gate_controller.services.api_client import ApiClient, ApiUnavailableError, InvalidResponseError, PermanentEventError
from gate_controller.services.tag_filter import TagFilter
from gate_controller.storage.event_queue import EventQueue
from gate_controller.tests.helpers import EPC1, FakeBackend, FakeResponse
from gate_controller.tests.test_contract_flow import build


def test_poisoned_queue_row_does_not_block_valid_events(tmp_path):
    path = tmp_path / "events.db"
    queue = EventQueue(path)
    queue.enqueue({"event_id": "broken"})
    queue.enqueue({"event_id": "valid"})
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute(
            "UPDATE pending_events SET payload = ? WHERE event_id = ?", ("{malformed", "broken")
        )
    api = MagicMock()

    queue.flush(api)

    api.send_event.assert_called_once_with({"event_id": "valid"})
    assert queue.get_pending_events() == []
    assert queue.get_failed_events() == [
        {"event_id": "broken", "error_reason": "Invalid queued event payload"}
    ]


def test_structurally_invalid_reason_does_not_stall_restart_replay(tmp_path):
    queue = EventQueue(tmp_path / "events.db")
    rejected = {"event_id": "broken", "decision": "ERROR", "reason": ["API_ERROR"]}
    valid = {"event_id": "valid"}
    queue.enqueue(rejected)
    queue.enqueue(valid)
    api = MagicMock()
    api.send_event.side_effect = [PermanentEventError("422"), None]

    queue.flush(api)

    assert [call.args[0] for call in api.send_event.call_args_list] == [rejected, valid]
    assert queue.get_pending_events() == []
    assert queue.get_failed_events() == [rejected]


def test_event_too_large_is_retained_as_failed_without_blocking_next_record(tmp_path):
    queue = EventQueue(tmp_path / "events.db")
    queue.enqueue({"event_id": "too-large"})
    queue.enqueue({"event_id": "ok"})
    transport = MagicMock()
    transport.post.side_effect = [FakeResponse(413, {}), FakeResponse(201, {"saved": True, "duplicate": False})]

    queue.flush(ApiClient(Config(), client=transport))

    assert transport.post.call_count == 2
    assert queue.get_pending_events() == []
    assert queue.get_failed_events() == [{"event_id": "too-large"}]


def test_one_retry_pass_reads_and_sends_only_the_bounded_batch(tmp_path):
    queue = EventQueue(tmp_path / "events.db")
    for index in range(102):
        queue.enqueue({"event_id": str(index)})
    api = MagicMock()

    queue.flush(api)

    assert [c.args[0]["event_id"] for c in api.send_event.call_args_list] == [
        str(n) for n in range(100)
    ]
    assert queue.get_pending_events() == [{"event_id": "100"}, {"event_id": "101"}]


def test_lost_acknowledgment_replays_same_event_after_restart(tmp_path):
    class LostAcknowledgmentBackend(FakeBackend):
        def _event(self, body):
            first_delivery = body["event_id"] not in self.events
            response = super()._event(body)
            if first_delivery:
                raise httpx.ReadTimeout("Connection failed after server commit")
            return response

    service, backend, _, queue = build(tmp_path, backend=LostAcknowledgmentBackend())
    assert service.process_tags([EPC1]) == "ALLOW"
    (sent_id,) = backend.events
    assert queue.get_pending_events() == [backend.events[sent_id]]

    restarted = EventQueue(queue.db_path)
    restarted.flush(service.api_client)

    assert restarted.get_pending_events() == []
    assert list(backend.events) == [sent_id]


@pytest.mark.parametrize(
    ("status", "payload"),
    [
        (200, {"saved": True}),
        (200, {"saved": "false", "duplicate": True}),
        (201, {"saved": False, "duplicate": True}),
    ],
)
def test_malformed_acknowledgment_never_drops_a_pending_event(tmp_path, status, payload):
    transport = MagicMock()
    transport.post.return_value = FakeResponse(status, payload)
    api = ApiClient(Config(), client=transport)
    queue = EventQueue(tmp_path / "events.db")
    queue.enqueue({"event_id": "keep"})

    queue.flush(api)

    assert queue.get_pending_events() == [{"event_id": "keep"}]
    with pytest.raises(InvalidResponseError):
        api.send_event({"event_id": "keep"})


def test_verify_outage_queues_without_second_foreground_network_timeout(tmp_path):
    service, _, output, queue = build(tmp_path)
    service.api_client = MagicMock()
    service.api_client.verify_tags.side_effect = ApiUnavailableError("connection timeout")

    assert service.process_tags([EPC1]) == "ERROR"

    service.api_client.send_event.assert_not_called()
    assert output.decisions == ["ERROR"]
    (pending,) = queue.get_pending_events()
    assert pending["reason"] == "API_UNAVAILABLE"


@pytest.mark.parametrize("overflow", ["tag count", "EPC length"])
def test_oversized_batch_never_verifies_a_partial_scan(tmp_path, monkeypatch, overflow):
    service, backend, output, _ = build(tmp_path)
    reader = MagicMock()
    surplus = [f"{tag:03X}" for tag in range(256)] if overflow == "tag count" else ["A" * 257]
    reader.read_tags.side_effect = [[EPC1], surplus, None]
    monkeypatch.setattr("gate_controller.main.time.monotonic", lambda: 0)

    run_read_loop(reader, service, TagFilter(batch_window_ms=1000))

    assert backend.verify_requests == []
    assert output.decisions == ["ERROR"]
    (event,) = backend.events.values()
    assert event["decision"] == "ERROR"
    assert event["reason"] == "INVALID_RESPONSE"
    assert event["rfid_tags"] == []


def test_oversized_input_line_is_discarded_and_next_scan_succeeds(tmp_path, monkeypatch):
    service, backend, output, _ = build(tmp_path)
    stdin = TextIOWrapper(BytesIO(b"A" * 70000 + b"\n" + EPC1.encode() + b"\n"))
    monkeypatch.setattr(sys, "stdin", stdin)
    monkeypatch.setattr("gate_controller.readers.mock_reader.select.select", lambda *args: ([stdin], [], []))
    now = count()
    monkeypatch.setattr("gate_controller.main.time.monotonic", lambda: next(now))
    with stdin:
        run_read_loop(MockReader(), service, TagFilter(batch_window_ms=500))

    assert [request["rfid_tags"] for request in backend.verify_requests] == [[EPC1]]
    assert output.decisions == ["ERROR", "ALLOW"]


def test_gate_log_rotates_and_keeps_only_three_archives(tmp_path, monkeypatch):
    handlers = []
    monkeypatch.setattr(logging, "basicConfig", lambda **settings: handlers.extend(settings["handlers"]))
    log = tmp_path / "gate.log"
    setup_logging(log)
    record = logging.LogRecord("gate", logging.INFO, "", 1, "a" * (384 * 1024), (), None)
    try:
        for _ in range(12):
            handlers[0].handle(record)
        logs = list(tmp_path.glob("gate.log*"))
        assert len(logs) == 4
        assert all(file.stat().st_size < 1024 * 1024 for file in logs)
    finally:
        for handler in handlers:
            handler.close()


def test_mock_indicator_returns_to_idle_when_shutdown_interrupts_dwell(monkeypatch):
    stopping = Event()
    indicator_on = Event()
    messages = []

    def record(message):
        messages.append(message)
        if message.endswith("ON"):
            indicator_on.set()

    monkeypatch.setattr("gate_controller.hardware.mock_output.print", record, raising=False)
    output = MockOutput(Config(green_led_duration_seconds=60), should_stop=stopping.is_set)
    worker = Thread(target=output.show_decision, args=("ALLOW",), daemon=True)
    worker.start()
    try:
        assert indicator_on.wait(timeout=1)
    finally:
        stopping.set()
        worker.join(timeout=2)
    assert not worker.is_alive()
    assert messages == ["[GPIO] GREEN_LED ON", "[GPIO] GREEN_LED OFF"]


@pytest.mark.skipif(os.name != "posix", reason="The Raspberry Pi gate CLI uses POSIX terminals and signals")
def test_sigterm_closes_gate_workers_while_input_is_open(tmp_path):
    path = tmp_path / "events.db"
    logfile = tmp_path / "gate.log"
    env = dict(
        os.environ,
        API_BASE_URL="http://127.0.0.1:1",
        DEVICE_API_KEY=secrets.token_hex(32),
        EVENT_QUEUE_PATH=str(path),
        LOG_PATH=str(logfile),
        HEARTBEAT_INTERVAL_SECONDS="0.05",
        HTTP_TIMEOUT_SECONDS="0.15",
    )
    env.pop("TLS_CA_FILE", None)
    with subprocess.Popen(
        [sys.executable, "-m", "gate_controller.main", "--mode", "mock"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        encoding="utf-8", env=env,
    ) as gate:
        try:
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline and gate.poll() is None:
                if logfile.exists() and "[HEARTBEAT]" in logfile.read_text(encoding="utf-8"):
                    break
                time.sleep(0.05)
            else:
                pytest.fail("Gate process failed to start its heartbeat worker")
            gate.send_signal(signal.SIGTERM)
            assert gate.wait(timeout=3) == 0
            assert "Outputs closed (IDLE)" in gate.stdout.read()
            assert EventQueue(path).get_pending_events() == []
        finally:
            if gate.poll() is None:
                gate.kill()
