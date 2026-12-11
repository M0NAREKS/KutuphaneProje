"""API sözleşmesine (PDF) uygunluk: alan adları, olay gövdesi, kuyruk, heartbeat."""
import pytest
from gate_controller.config import Config
from gate_controller.services.api_client import ApiClient, InvalidResponseError, PermanentEventError
from gate_controller.services.gate_service import GateService
from gate_controller.storage.event_queue import EventQueue
from gate_controller.tests.helpers import EPC1, EPC2, UNKNOWN, FakeBackend, FakeResponse, RecordingOutput

EVENT_KEYS = {"event_id", "device_id", "rfid_tags", "decision", "reason", "results", "observed_at"}


def build(tmp_path, backend=None):
    backend = backend or FakeBackend()
    config = Config()
    api = ApiClient(config, client=backend)
    out = RecordingOutput()
    queue = EventQueue(db_path=str(tmp_path / "events.db"))
    return GateService(config, api, out, queue), backend, out, queue


def test_allow_flow_uses_contract_fields(tmp_path):
    service, backend, out, queue = build(tmp_path)
    assert service.process_tags([EPC1]) == "ALLOW"
    req = backend.verify_requests[0]
    assert req["rfid_tags"] == [EPC1] and req["device_id"] == "GATE_01"
    (event,) = backend.events.values()
    assert set(event) == EVENT_KEYS
    assert event["event_id"] == req["request_id"]  # event_id = request_id
    assert event["reason"] is None and event["observed_at"].endswith("Z")
    assert event["results"][0]["book_title"] == "Suç ve Ceza"
    assert queue.get_pending_events() == [] and out.decisions == ["ALLOW"]


def test_deny_review_and_precedence(tmp_path):
    service, backend, out, queue = build(tmp_path)
    assert service.process_tags([EPC2]) == "DENY"
    assert service.process_tags([EPC1, EPC2]) == "DENY"
    assert service.process_tags([UNKNOWN]) == "REVIEW"
    assert service.process_tags([UNKNOWN, EPC2]) == "DENY"
    backend.loans.add(EPC2)
    assert service.process_tags([EPC1, EPC2]) == "ALLOW"
    backend.loans.discard(EPC1)
    assert service.process_tags([EPC1]) == "DENY"


def test_server_down_error_event_queued_then_sent_with_same_id(tmp_path):
    service, backend, out, queue = build(tmp_path)
    backend.down = True
    assert service.process_tags([EPC1]) == "ERROR"
    (pending,) = queue.get_pending_events()
    assert pending["reason"] == "API_UNAVAILABLE" and pending["results"] == []
    backend.down = False
    verifies, shown = len(backend.verify_requests), list(out.decisions)
    queue.flush(service.api_client)
    assert queue.get_pending_events() == []
    assert list(backend.events) == [pending["event_id"]]
    assert backend.events[pending["event_id"]] == pending  # gövde değişmeden
    assert len(backend.verify_requests) == verifies and out.decisions == shown  # yeniden sorgu/alarm yok


def test_never_reuses_old_allow(tmp_path):
    service, backend, out, queue = build(tmp_path)
    assert service.process_tags([EPC1]) == "ALLOW"
    backend.down = True
    assert service.process_tags([EPC1]) == "ERROR"


def test_bad_responses_never_approve(tmp_path):
    def wrong_id(r): r["request_id"] = "stale"; return r
    def drop(r): r["results"] = r["results"][:1]; return r
    def extra(r): r["results"].append(dict(r["results"][0], rfid_epc="E2FF")); return r
    def force_allow(r): r["decision"] = "ALLOW"; r["allowed"] = True; return r
    def bad_allowed(r): r["allowed"] = not r["allowed"]; return r
    for i, mutate in enumerate((wrong_id, drop, extra, force_allow, bad_allowed)):
        service, backend, out, queue = build(_sub(tmp_path, i))
        backend.mutate_verify = mutate
        assert service.process_tags([EPC1, EPC2]) == "ERROR"
        assert "ALLOW" not in out.decisions


def _sub(tmp_path, name):
    d = tmp_path / str(name)
    d.mkdir()
    return d


def test_invalid_response_reason(tmp_path):
    service, backend, out, queue = build(tmp_path)
    backend.mutate_verify = lambda r: dict(r, request_id="stale")
    service.process_tags([EPC1])
    # olay gönderildi; reason INVALID_RESPONSE, results boş
    (event,) = backend.events.values()
    assert event["decision"] == "ERROR" and event["reason"] == "INVALID_RESPONSE" and event["results"] == []


def test_conflict_409_goes_to_failed_not_pending(tmp_path):
    service, backend, out, queue = build(tmp_path)
    backend.down = True
    service.process_tags([EPC1])
    (pending,) = queue.get_pending_events()
    backend.down = False
    backend.events[pending["event_id"]] = {"farkli": "govde"}
    queue.flush(service.api_client)
    assert queue.get_pending_events() == []
    assert [e["event_id"] for e in queue.get_failed_events()] == [pending["event_id"]]


def test_auth_error_keeps_event_pending_and_does_not_block_forever(tmp_path):
    service, backend, out, queue = build(tmp_path)
    backend.down = True
    service.process_tags([EPC1])
    backend.down = False
    backend.force_status = 401
    queue.flush(service.api_client)
    assert len(queue.get_pending_events()) == 1  # yetki düzelince gönderilir
    backend.force_status = None
    queue.flush(service.api_client)
    assert queue.get_pending_events() == []


def test_output_failure_does_not_lose_event(tmp_path):
    service, backend, out, queue = build(tmp_path)

    def boom(decision):
        raise RuntimeError("gpio")

    out.show_decision = boom
    assert service.process_tags([EPC1]) == "ALLOW"
    assert len(backend.events) == 1


def test_heartbeat_path_and_mode(tmp_path):
    service, backend, out, queue = build(tmp_path)
    service.api_client.send_heartbeat()
    assert backend.paths[-1] == "/api/v1/devices/heartbeat"
    assert backend.heartbeats[0]["device_id"] == "GATE_01"
    assert backend.heartbeats[0]["reader_mode"] in ("MOCK", "REAL")


def test_event_response_without_saved_or_duplicate_is_not_success():
    backend = FakeBackend()
    api = ApiClient(Config(), client=backend)
    backend.post = lambda path, json=None: FakeResponse(200, {"ok": True})
    with pytest.raises(InvalidResponseError):
        api.send_event({"event_id": "x"})


def test_event_409_is_permanent():
    backend = FakeBackend()
    api = ApiClient(Config(), client=backend)
    backend.events["x"] = {"other": 1}
    ev = {"event_id": "x", "device_id": "GATE_01", "rfid_tags": [], "decision": "ERROR",
          "reason": "API_UNAVAILABLE", "results": [], "observed_at": "2026-12-01T15:10:00Z"}
    with pytest.raises(PermanentEventError):
        api.send_event(ev)
