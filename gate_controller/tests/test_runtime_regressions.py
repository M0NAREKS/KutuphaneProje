import logging
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import MagicMock

import httpx
import pytest

from gate_controller.config import Config, GATE_DIR
from gate_controller.main import run_read_loop
from gate_controller.services.api_client import ApiClient, ApiUnavailableError, InvalidResponseError
from gate_controller.services.heartbeat import HeartbeatWorker
from gate_controller.services.tag_filter import TagFilter
from gate_controller.storage.event_queue import EventQueue
from gate_controller.tests.helpers import EPC1, FakeResponse
from gate_controller.tests.test_contract_flow import build


def test_config_uses_gate_env_and_shell_overrides(tmp_path, monkeypatch):
    env_file = tmp_path / "gate.env"
    env_file.write_text(
        "DEVICE_ID=file-id\nAPI_BASE_URL=https://192.0.2.1:8000/\n"
        f"DEVICE_API_KEY={'ab' * 32}\n"
        "EVENT_QUEUE_PATH=storage/pending.db\nREADER_MODE=REAL\n",
        encoding="utf-8",
    )
    for name in ("API_BASE_URL", "DEVICE_API_KEY", "EVENT_QUEUE_PATH", "READER_MODE", "TLS_CA_FILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("DEVICE_ID", "shell-id")
    monkeypatch.chdir(tmp_path)

    config = Config.from_env(env_file)
    assert config.device_id == "shell-id"
    assert config.api_base_url == "https://192.0.2.1:8000"
    assert config.event_queue_path == GATE_DIR / "storage" / "pending.db"
    assert config.reader_mode == "REAL"
    assert Config.from_env(env_file, mode="mock").reader_mode == "MOCK"


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("HEARTBEAT_INTERVAL_SECONDS", "0"),
        ("HTTP_TIMEOUT_SECONDS", "nan"),
        ("TAG_BATCH_WINDOW_MS", "-1"),
        ("API_BASE_URL", "file:///tmp/backend"),
    ],
)
def test_config_rejects_invalid_values(tmp_path, monkeypatch, key, value):
    monkeypatch.setenv("DEVICE_API_KEY", "development-test-key")
    monkeypatch.setenv(key, value)
    with pytest.raises(ValueError, match=key):
        Config.from_env(tmp_path / ".env")


def test_read_loop_batches_tags_suppresses_repeats_and_flushes_on_eof(monkeypatch):
    time_after_read = 0.0
    readings = iter([
        (0.0, ["a1", "A1", "not hex"]),
        (0.2, ["B2"]),
        (0.5, []),
        (0.6, ["A1", "C3"]),
        (0.7, None),
    ])

    def read_tags(timeout_seconds):
        nonlocal time_after_read
        assert timeout_seconds >= 0
        time_after_read, tags = next(readings)
        return tags

    reader = MagicMock()
    reader.read_tags.side_effect = read_tags
    service = MagicMock()
    monkeypatch.setattr("gate_controller.main.time.monotonic", lambda: time_after_read)

    run_read_loop(reader, service, TagFilter(batch_window_ms=500, absence_reset_seconds=2.0))

    assert [call.args[0] for call in service.process_tags.call_args_list] == [["A1", "B2"], ["C3"]]


@pytest.mark.parametrize(
    ("response", "exception"),
    [
        (FakeResponse(401, {}), InvalidResponseError),
        (FakeResponse(503, {}), ApiUnavailableError),
        (FakeResponse(200, {"ok": False}), InvalidResponseError),
        (FakeResponse(200, bad_json=True), InvalidResponseError),
        (httpx.ConnectError("backend down"), ApiUnavailableError),
    ],
)
def test_heartbeat_reports_transport_http_and_contract_failures(response, exception):
    transport = MagicMock()
    if isinstance(response, Exception):
        transport.post.side_effect = response
    else:
        transport.post.return_value = response
    with pytest.raises(exception):
        ApiClient(Config(), client=transport).send_heartbeat()


def test_heartbeat_retries_after_error_and_stops(caplog):
    api_client = MagicMock()
    recovered = Event()

    def heartbeat():
        if api_client.send_heartbeat.call_count == 1:
            raise InvalidResponseError("Heartbeat HTTP 401")
        recovered.set()

    api_client.send_heartbeat.side_effect = heartbeat
    worker = HeartbeatWorker(api_client, interval_seconds=0.01)
    with caplog.at_level(logging.INFO), ThreadPoolExecutor(max_workers=1) as executor:
        worker.start()
        try:
            assert recovered.wait(timeout=2)
        finally:
            executor.submit(worker.stop).result(timeout=2)

    assert "Heartbeat HTTP 401" in caplog.text
    assert "Bağlantı yeniden kuruldu" in caplog.text
    assert not worker._thread.is_alive()


@pytest.mark.parametrize("failure", ["verify exception", "unhashable EPC", "missing result reason"])
def test_invalid_verify_never_shows_allow_and_uses_canonical_error(tmp_path, failure):
    service, backend, output, queue = build(tmp_path)

    def mutate(response):
        if failure == "verify exception":
            raise RuntimeError("unexpected verify failure")
        if failure == "unhashable EPC":
            response["results"][0]["rfid_epc"] = [EPC1]
        else:
            del response["results"][0]["reason"]
        return response

    backend.mutate_verify = mutate
    assert service.process_tags([EPC1]) == "ERROR"
    assert output.decisions == ["ERROR"]
    assert queue.get_pending_events() == []
    (event,) = backend.events.values()
    assert event["reason"] == "INVALID_RESPONSE"
    assert event["results"] == []


def test_queue_delivers_legacy_pending_event_with_a_canonical_reason(tmp_path):
    path = tmp_path / "events.db"
    EventQueue(path).enqueue({"event_id": "old", "decision": "ERROR", "reason": "UNEXPECTED_ERROR"})
    restarted_queue = EventQueue(path)
    api_client = MagicMock()

    restarted_queue.flush(api_client)

    api_client.send_event.assert_called_once_with(
        {"event_id": "old", "decision": "ERROR", "reason": "INVALID_RESPONSE"}
    )
    assert restarted_queue.get_pending_events() == []


def test_foreground_and_retry_cannot_both_send_same_pending_event(tmp_path):
    queue = EventQueue(tmp_path / "events.db")
    queue.enqueue({"event_id": "queued"})
    api_client = MagicMock()
    started = Event()
    proceed = Event()

    def send_event(payload):
        assert payload == {"event_id": "queued"}
        started.set()
        assert proceed.wait(timeout=2)

    api_client.send_event.side_effect = send_event
    with ThreadPoolExecutor(max_workers=2) as executor:
        pending = executor.submit(queue.deliver, "queued", api_client)
        try:
            assert started.wait(timeout=2)
            retry = executor.submit(queue.flush, api_client)
        finally:
            proceed.set()
        assert pending.result(timeout=2)
        retry.result(timeout=2)

    api_client.send_event.assert_called_once()
    assert queue.get_pending_events() == []


def test_retry_stops_between_pending_events(tmp_path):
    queue = EventQueue(tmp_path / "events.db")
    for event_id in ("first", "second"):
        queue.enqueue({"event_id": event_id})
    api_client = MagicMock()
    stop = Event()
    api_client.send_event.side_effect = lambda event: stop.set()

    queue.flush(api_client, stop_event=stop)

    api_client.send_event.assert_called_once_with({"event_id": "first"})
    assert queue.get_pending_events() == [{"event_id": "second"}]
