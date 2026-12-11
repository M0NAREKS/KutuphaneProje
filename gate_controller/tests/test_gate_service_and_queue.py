from pathlib import Path
from unittest.mock import MagicMock
import pytest
from pytest import MonkeyPatch

from gate_controller.config import Config
from gate_controller.hardware.mock_output import MockOutput
from gate_controller.readers.mock_reader import MockReader
from gate_controller.services.api_client import (
    ApiClient,
    ApiUnavailableError,
    InvalidResponseError,
    PermanentEventError,
)
from gate_controller.services.gate_service import GateService
from gate_controller.storage.event_queue import EventQueue


def test_gate_service_queues_event_when_api_unavailable(tmp_path: Path):
    config = Config()
    mock_api = MagicMock()
    mock_api.verify_tags.side_effect = ApiUnavailableError("Bağlantı yok")
    mock_api.send_event.side_effect = ApiUnavailableError("Bağlantı yok")

    output = MockOutput(config)
    queue = EventQueue(db_path=str(tmp_path / "events.db"))
    service = GateService(config, mock_api, output, queue)

    decision = service.process_tags(["E2000001"])

    assert decision == "ERROR"
    assert len(queue.get_pending_events()) == 1


def test_event_queue_persistence_and_flush(tmp_path: Path):
    db_file = str(tmp_path / "events.db")
    queue = EventQueue(db_path=db_file)
    queue.enqueue({"event_id": "evt-1", "tags": ["E2000001"]})
    queue.enqueue({"event_id": "evt-2", "tags": ["E2000002"]})

    queue2 = EventQueue(db_path=db_file)
    assert len(queue2.get_pending_events()) == 2

    mock_api = MagicMock()
    mock_api.send_event.side_effect = [
        None,
        PermanentEventError("409 Conflict"),
    ]
    queue2.flush(mock_api)

    assert len(queue2.get_pending_events()) == 0


def test_mock_reader_returns_none_on_eof(monkeypatch: MonkeyPatch):
    def raise_eof(_prompt):
        raise EOFError

    monkeypatch.setattr("builtins.input", raise_eof)
    reader = MockReader()
    assert reader.read_tags() is None


def test_mock_reader_filters_non_hex_input(monkeypatch: MonkeyPatch):
    monkeypatch.setattr("builtins.input", lambda _: "xyz, E2000001, 123G")
    reader = MockReader()
    assert reader.read_tags() == ["E2000001"]


def test_api_client_rejects_inconsistent_decision():
    config = Config()
    client = ApiClient(config)
    bad_payload = {
        "request_id": "req-1",
        "decision": "ALLOW",
        "results": [{"epc": "E2000001", "decision": "DENY"}],
    }
    with pytest.raises(InvalidResponseError):
        client._validate_verify_response(bad_payload, "req-1")