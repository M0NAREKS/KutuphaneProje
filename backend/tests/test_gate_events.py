"""Aşama 4: POST/GET /api/v1/gate/events (PDF sayfa 8; docs/test-scenarios.md EV-01…EV-11)."""

import copy

import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.database import open_connection
from backend.tests.conftest import DEVICE_HEADERS, FakeClock

EVENTS = "/api/v1/gate/events"
EVENT_ID = "550e8400-e29b-41d4-a716-446655440000"

# PDF sayfa 8'deki örnek olay gövdesi.
PDF_EVENT = {
    "event_id": EVENT_ID,
    "device_id": "GATE_01",
    "rfid_tags": ["E20000000000000000000001"],
    "decision": "ALLOW", "reason": None,
    "results": [{"rfid_epc": "E20000000000000000000001", "copy_id": 1, "book_title": "Suç ve Ceza",
                 "decision": "ALLOW", "reason": "ACTIVE_LOAN"}],
    "observed_at": "2026-12-01T15:10:00Z",
}

ERROR_EVENT = {
    "event_id": "6f1c2d3e-4b5a-4c6d-8e7f-001122334455",
    "device_id": "GATE_01",
    "rfid_tags": ["E20000000000000000000002"],
    "decision": "ERROR", "reason": "API_UNAVAILABLE",
    "results": [],
    "observed_at": "2026-12-01T15:20:00Z",
}


def post_event(client: TestClient, body: dict, headers: dict | None = None):
    return client.post(EVENTS, json=body, headers=DEVICE_HEADERS if headers is None else headers)


def event_with(**changes) -> dict:
    body = copy.deepcopy(PDF_EVENT)
    body.update(changes)
    return body


def make_event(index: int, decision: str = "DENY", observed_at: str | None = None) -> dict:
    tag = f"E2000000000000000000{index:04X}"
    if decision == "ERROR":
        reason, results = "API_UNAVAILABLE", []
    else:
        reason = None
        result_reason = {"ALLOW": "ACTIVE_LOAN", "DENY": "NOT_BORROWED", "REVIEW": "UNKNOWN_TAG"}[decision]
        results = [{"rfid_epc": tag, "copy_id": None if decision == "REVIEW" else 2,
                    "book_title": None if decision == "REVIEW" else "1984",
                    "decision": decision, "reason": result_reason}]
    return {
        "event_id": f"00000000-0000-4000-8000-{index:012d}",
        "device_id": "GATE_01",
        "rfid_tags": [tag],
        "decision": decision, "reason": reason, "results": results,
        "observed_at": observed_at or f"2026-12-01T{10 + index // 60:02d}:{index % 60:02d}:00Z",
    }


def _event_count(settings: Settings) -> int:
    with open_connection(settings.database_path) as conn:
        return conn.execute("SELECT COUNT(*) FROM gate_events").fetchone()[0]


# --- Kayıt ve tekrar gönderim -------------------------------------------------


def test_new_event_is_saved_with_201(lan_client: TestClient, client: TestClient) -> None:  # EV-01
    response = post_event(lan_client, PDF_EVENT)

    assert response.status_code == 201
    assert response.json() == {"saved": True, "duplicate": False}
    events = client.get(EVENTS).json()
    assert events == [{**PDF_EVENT, "received_at": "2026-12-02T10:00:00Z"}]


def test_same_event_id_and_same_body_is_duplicate(
    lan_client: TestClient, clock: FakeClock, seeded_settings: Settings, client: TestClient
) -> None:  # EV-02
    post_event(lan_client, PDF_EVENT)
    clock.advance(minutes=5)

    response = post_event(lan_client, PDF_EVENT)

    assert response.status_code == 200
    assert response.json() == {"saved": True, "duplicate": True}
    assert _event_count(seeded_settings) == 1
    # İlk kaydın received_at değeri değişmez.
    assert client.get(EVENTS).json()[0]["received_at"] == "2026-12-02T10:00:00Z"


def test_duplicate_detection_ignores_timestamp_notation(lan_client: TestClient) -> None:
    post_event(lan_client, PDF_EVENT)

    same_instant = event_with(observed_at="2026-12-01T18:10:00+03:00")
    response = post_event(lan_client, same_instant)

    assert response.status_code == 200
    assert response.json()["duplicate"] is True


def test_event_id_comparison_is_case_insensitive(lan_client: TestClient, seeded_settings: Settings) -> None:
    post_event(lan_client, PDF_EVENT)

    response = post_event(lan_client, event_with(event_id=EVENT_ID.upper()))

    assert response.json() == {"saved": True, "duplicate": True}
    assert _event_count(seeded_settings) == 1


@pytest.mark.parametrize(
    "changes",
    [
        {"decision": "DENY", "results": [{"rfid_epc": "E20000000000000000000001", "copy_id": 1,
                                          "book_title": "Suç ve Ceza", "decision": "DENY",
                                          "reason": "NOT_BORROWED"}]},
        {"observed_at": "2026-12-01T15:10:01Z"},
        {"rfid_tags": ["E20000000000000000000001", "E20000000000000000000002"]},
        {"results": [{"rfid_epc": "E20000000000000000000001", "copy_id": 1, "book_title": "Crime",
                      "decision": "ALLOW", "reason": "ACTIVE_LOAN"}]},
        {"decision": "ERROR", "reason": "INVALID_RESPONSE", "results": []},
    ],
    ids=["decision", "observed_at", "rfid_tags", "results", "error-instead"],
)
def test_same_event_id_with_different_body_returns_409(
    lan_client: TestClient, client: TestClient, changes: dict
) -> None:  # EV-03
    post_event(lan_client, PDF_EVENT)

    response = post_event(lan_client, event_with(**changes))

    assert response.status_code == 409
    assert isinstance(response.json()["detail"], str)
    stored = client.get(EVENTS).json()
    assert len(stored) == 1
    assert stored[0]["decision"] == "ALLOW"


def test_received_at_is_generated_by_server(lan_client: TestClient, client: TestClient, clock: FakeClock) -> None:
    clock.advance(seconds=42)

    post_event(lan_client, {**PDF_EVENT, "received_at": "1999-01-01T00:00:00Z"})

    assert client.get(EVENTS).json()[0]["received_at"] == "2026-12-02T10:00:42Z"


# --- ERROR olayları -----------------------------------------------------------


@pytest.mark.parametrize("reason", ["API_UNAVAILABLE", "INVALID_RESPONSE"])
def test_error_event_with_empty_results_is_saved(lan_client: TestClient, client: TestClient, reason: str) -> None:  # EV-04
    response = post_event(lan_client, {**ERROR_EVENT, "reason": reason})

    assert response.status_code == 201
    stored = client.get(EVENTS).json()[0]
    assert stored["decision"] == "ERROR"
    assert stored["reason"] == reason
    assert stored["results"] == []


@pytest.mark.parametrize(
    "changes",
    [
        {"results": PDF_EVENT["results"]},  # EV-05: ERROR'da results dolu olamaz
        {"reason": None},
        {"reason": "TIMEOUT"},
        {"reason": "ACTIVE_LOAN"},
    ],
    ids=["results-not-empty", "reason-null", "reason-unknown", "reason-from-results"],
)
def test_invalid_error_event_returns_422(lan_client: TestClient, changes: dict) -> None:
    assert post_event(lan_client, {**ERROR_EVENT, **changes}).status_code == 422


# --- Gövde doğrulaması --------------------------------------------------------


@pytest.mark.parametrize(
    "changes",
    [
        {"reason": "ACTIVE_LOAN"},                       # EV-06: başarılı sorguda reason null olmalı
        {"decision": "MAYBE"},
        {"decision": "allow"},
        {"event_id": "not-a-uuid"},
        {"event_id": None},
        {"observed_at": "2026-12-01T15:10:00"},          # saat dilimi yok
        {"observed_at": "yesterday"},
        {"rfid_tags": "E20000000000000000000001"},
        {"results": [{"rfid_epc": "E20000000000000000000001", "copy_id": 1, "book_title": "x",
                      "decision": "ERROR", "reason": "ACTIVE_LOAN"}]},
        {"results": [{"rfid_epc": "E20000000000000000000001", "copy_id": 1, "book_title": "x",
                      "decision": "ALLOW", "reason": "SOMETHING"}]},
        {"results": []},                                 # başarılı sorguda sonuç boş olamaz
        {"rfid_tags": []},                               # başarılı sorguda etiket listesi boş olamaz
    ],
)
def test_invalid_event_body_returns_422(lan_client: TestClient, seeded_settings: Settings, changes: dict) -> None:
    response = post_event(lan_client, event_with(**changes))

    assert response.status_code == 422
    assert _event_count(seeded_settings) == 0


@pytest.mark.parametrize("missing", ["event_id", "device_id", "rfid_tags", "decision", "results", "observed_at"])
def test_missing_event_field_returns_422(lan_client: TestClient, missing: str) -> None:
    body = copy.deepcopy(PDF_EVENT)
    del body[missing]

    assert post_event(lan_client, body).status_code == 422


# --- Cihaz kimlik doğrulaması -------------------------------------------------


def test_event_with_wrong_key_returns_401(lan_client: TestClient, seeded_settings: Settings) -> None:
    response = post_event(lan_client, PDF_EVENT, headers={"X-Device-Key": "wrong"})

    assert response.status_code == 401
    assert _event_count(seeded_settings) == 0


def test_event_without_key_returns_401(lan_client: TestClient) -> None:
    assert post_event(lan_client, PDF_EVENT, headers={}).status_code == 401


def test_event_for_other_device_returns_401(lan_client: TestClient) -> None:
    assert post_event(lan_client, event_with(device_id="GATE_02")).status_code == 401


def test_event_from_loopback_with_key_is_accepted(client: TestClient) -> None:
    assert post_event(client, PDF_EVENT).status_code == 201


# --- Olay listesi (görevli) ---------------------------------------------------


def test_list_events_newest_first_with_default_limit_50(lan_client: TestClient, client: TestClient) -> None:  # EV-07
    for index in range(55):
        assert post_event(lan_client, make_event(index)).status_code == 201

    events = client.get(EVENTS).json()

    assert len(events) == 50
    observed = [event["observed_at"] for event in events]
    assert observed == sorted(observed, reverse=True)
    assert events[0]["event_id"] == "00000000-0000-4000-8000-000000000054"


def test_list_events_limit_up_to_100(lan_client: TestClient, client: TestClient) -> None:
    for index in range(105):
        post_event(lan_client, make_event(index))

    assert len(client.get(EVENTS, params={"limit": 100}).json()) == 100
    assert len(client.get(EVENTS, params={"limit": 3}).json()) == 3
    assert len(client.get(EVENTS, params={"limit": 1}).json()) == 1


@pytest.mark.parametrize("limit", [0, -1, 101, "abc"])
def test_list_events_invalid_limit_returns_422(client: TestClient, limit) -> None:  # EV-08
    assert client.get(EVENTS, params={"limit": limit}).status_code == 422


def test_list_events_filter_by_decision(lan_client: TestClient, client: TestClient) -> None:  # EV-09
    for index, decision in enumerate(["ALLOW", "DENY", "REVIEW", "ERROR", "DENY"]):
        post_event(lan_client, make_event(index, decision))

    denied = client.get(EVENTS, params={"decision": "DENY"}).json()
    errors = client.get(EVENTS, params={"decision": "ERROR"}).json()

    assert [e["decision"] for e in denied] == ["DENY", "DENY"]
    assert len(errors) == 1
    assert errors[0]["results"] == []


@pytest.mark.parametrize("decision", ["MAYBE", "deny", ""])
def test_list_events_invalid_decision_returns_422(client: TestClient, decision: str) -> None:
    assert client.get(EVENTS, params={"decision": decision}).status_code == 422


def test_list_events_date_range_is_inclusive(lan_client: TestClient, client: TestClient) -> None:  # EV-10
    times = ["2026-12-01T09:59:59Z", "2026-12-01T10:00:00Z", "2026-12-01T11:00:00Z",
             "2026-12-01T12:00:00Z", "2026-12-01T12:00:01Z"]
    for index, observed_at in enumerate(times):
        post_event(lan_client, make_event(index, observed_at=observed_at))

    events = client.get(EVENTS, params={"from": "2026-12-01T10:00:00Z", "to": "2026-12-01T12:00:00Z"}).json()

    assert [e["observed_at"] for e in events] == [
        "2026-12-01T12:00:00Z", "2026-12-01T11:00:00Z", "2026-12-01T10:00:00Z",
    ]


def test_list_events_with_only_from_or_to(lan_client: TestClient, client: TestClient) -> None:
    for index, observed_at in enumerate(["2026-12-01T10:00:00Z", "2026-12-01T11:00:00Z"]):
        post_event(lan_client, make_event(index, observed_at=observed_at))

    assert len(client.get(EVENTS, params={"from": "2026-12-01T11:00:00Z"}).json()) == 1
    assert len(client.get(EVENTS, params={"to": "2026-12-01T10:00:00Z"}).json()) == 1


def test_list_events_date_filter_accepts_offsets(lan_client: TestClient, client: TestClient) -> None:
    post_event(lan_client, make_event(0, observed_at="2026-12-01T10:00:00Z"))

    events = client.get(EVENTS, params={"from": "2026-12-01T13:00:00+03:00",
                                        "to": "2026-12-01T13:00:00+03:00"}).json()

    assert len(events) == 1


@pytest.mark.parametrize("params", [{"from": "2026-12-01T10:00:00"}, {"to": "not-a-date"}])
def test_list_events_invalid_dates_return_422(client: TestClient, params: dict) -> None:
    assert client.get(EVENTS, params=params).status_code == 422


def test_list_events_is_staff_only(lan_client: TestClient) -> None:
    assert lan_client.get(EVENTS, headers=DEVICE_HEADERS).status_code == 403


def test_list_events_empty_returns_array(client: TestClient) -> None:
    response = client.get(EVENTS)

    assert response.status_code == 200
    assert response.json() == []
