"""Aşama 4: POST /api/v1/gate/verify (PDF sayfa 7 ve 9; docs/test-scenarios.md TS-01…TS-07, GV-01…GV-12).

Kapı istekleri Pi'den, yani yerel ağdan (lan_client) ve X-Device-Key başlığıyla gönderilir.
"""

import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.database import open_connection
from backend.tests.conftest import DEVICE_HEADERS, FakeClock

VERIFY = "/api/v1/gate/verify"
REQUEST_ID = "550e8400-e29b-41d4-a716-446655440000"

EPC_1 = "E20000000000000000000001"  # BK0001 Suç ve Ceza (seed: ödünçte)
EPC_2 = "E20000000000000000000002"  # BK0002 1984 (seed: mevcut)
EPC_3 = "E20000000000000000000003"  # BK0003 Sefiller
UNKNOWN_EPC = "E20000000000000000009999"


def verify(client: TestClient, tags: list, request_id: str = REQUEST_ID, device_id: str = "GATE_01",
           headers: dict | None = None):
    return client.post(
        VERIFY,
        json={"device_id": device_id, "request_id": request_id, "rfid_tags": tags},
        headers=DEVICE_HEADERS if headers is None else headers,
    )


def _ok(response) -> dict:
    assert response.status_code == 200, response.text
    return response.json()


# --- PDF sayfa 9: test sırası -------------------------------------------------


def test_pdf_page_9_test_sequence(lan_client: TestClient, client: TestClient) -> None:
    # TS-01: BK0001 ödünçte → ALLOW
    body = _ok(verify(lan_client, [EPC_1]))
    assert body == {
        "request_id": REQUEST_ID, "decision": "ALLOW", "allowed": True,
        "results": [{"rfid_epc": EPC_1, "copy_id": 1, "book_title": "Suç ve Ceza",
                     "decision": "ALLOW", "reason": "ACTIVE_LOAN"}],
    }

    # TS-02: BK0002 ödünçte değil → DENY
    body = _ok(verify(lan_client, [EPC_2]))
    assert body == {
        "request_id": REQUEST_ID, "decision": "DENY", "allowed": False,
        "results": [{"rfid_epc": EPC_2, "copy_id": 2, "book_title": "1984",
                     "decision": "DENY", "reason": "NOT_BORROWED"}],
    }

    # TS-03: karışık grup → DENY (PDF sayfa 7'deki örnek cevabın birebir aynısı)
    body = _ok(verify(lan_client, [EPC_1, EPC_2]))
    assert body == {
        "request_id": REQUEST_ID, "decision": "DENY", "allowed": False,
        "results": [
            {"rfid_epc": EPC_1, "copy_id": 1, "book_title": "Suç ve Ceza",
             "decision": "ALLOW", "reason": "ACTIVE_LOAN"},
            {"rfid_epc": EPC_2, "copy_id": 2, "book_title": "1984",
             "decision": "DENY", "reason": "NOT_BORROWED"},
        ],
    }

    # TS-04 + TS-05: BK0002 aktif üyeye ödünç verilince iki kitap da ALLOW
    assert client.post("/api/v1/loans/borrow", json={"member_id": 2, "copy_id": 2}).status_code == 201
    body = _ok(verify(lan_client, [EPC_1, EPC_2]))
    assert body["decision"] == "ALLOW"
    assert body["allowed"] is True
    assert [(r["rfid_epc"], r["decision"], r["reason"]) for r in body["results"]] == [
        (EPC_1, "ALLOW", "ACTIVE_LOAN"), (EPC_2, "ALLOW", "ACTIVE_LOAN"),
    ]

    # TS-06 + TS-07: BK0001 iade edilince artık DENY
    assert client.post("/api/v1/loans/return", json={"copy_id": 1}).status_code == 200
    body = _ok(verify(lan_client, [EPC_1]))
    assert body["decision"] == "DENY"
    assert body["allowed"] is False
    assert body["results"] == [{"rfid_epc": EPC_1, "copy_id": 1, "book_title": "Suç ve Ceza",
                                "decision": "DENY", "reason": "NOT_BORROWED"}]


# --- Tanımsız etiket ve öncelik -----------------------------------------------


def test_unknown_epc_is_review_with_null_copy(lan_client: TestClient) -> None:  # GV-01
    body = _ok(verify(lan_client, [UNKNOWN_EPC]))

    assert body == {
        "request_id": REQUEST_ID, "decision": "REVIEW", "allowed": False,
        "results": [{"rfid_epc": UNKNOWN_EPC, "copy_id": None, "book_title": None,
                     "decision": "REVIEW", "reason": "UNKNOWN_TAG"}],
    }


def test_allowed_plus_unknown_is_review(lan_client: TestClient) -> None:  # GV-02
    body = _ok(verify(lan_client, [EPC_1, UNKNOWN_EPC]))

    assert body["decision"] == "REVIEW"
    assert body["allowed"] is False
    assert [r["decision"] for r in body["results"]] == ["ALLOW", "REVIEW"]


def test_deny_has_priority_over_review(lan_client: TestClient) -> None:  # GV-03
    body = _ok(verify(lan_client, [UNKNOWN_EPC, EPC_2]))

    assert body["decision"] == "DENY"
    assert body["allowed"] is False


def test_deny_has_priority_with_all_three_kinds(lan_client: TestClient) -> None:
    body = _ok(verify(lan_client, [EPC_1, UNKNOWN_EPC, EPC_2]))

    assert body["decision"] == "DENY"
    assert [r["decision"] for r in body["results"]] == ["ALLOW", "REVIEW", "DENY"]


def test_allowed_is_a_real_json_boolean(lan_client: TestClient) -> None:
    assert type(_ok(verify(lan_client, [EPC_1]))["allowed"]) is bool
    assert type(_ok(verify(lan_client, [EPC_2]))["allowed"]) is bool


# --- EPC normalleştirme ve tekilleştirme --------------------------------------


def test_lowercase_and_whitespace_epc_is_normalized(lan_client: TestClient) -> None:  # GV-04
    body = _ok(verify(lan_client, ["  e20000000000000000000001  "]))

    assert body["decision"] == "ALLOW"
    assert body["results"][0]["rfid_epc"] == EPC_1
    assert body["results"][0]["copy_id"] == 1


def test_duplicate_epcs_are_evaluated_once(lan_client: TestClient) -> None:  # GV-04
    body = _ok(verify(lan_client, [EPC_1, " e20000000000000000000001", EPC_1 + "\t"]))

    assert len(body["results"]) == 1
    assert body["results"][0]["rfid_epc"] == EPC_1


def test_results_keep_first_seen_order(lan_client: TestClient) -> None:
    body = _ok(verify(lan_client, [EPC_2, UNKNOWN_EPC, EPC_1, EPC_2.lower(), UNKNOWN_EPC]))

    assert [r["rfid_epc"] for r in body["results"]] == [EPC_2, UNKNOWN_EPC, EPC_1]


def test_leading_zeros_are_preserved(lan_client: TestClient, client: TestClient) -> None:
    epc = "0000000000000000000000AB"
    assert client.patch("/api/v1/copies/3/rfid", json={"rfid_epc": epc}).status_code == 200

    body = _ok(verify(lan_client, [" 0000000000000000000000ab "]))

    assert body["results"][0]["rfid_epc"] == epc
    assert body["results"][0]["copy_id"] == 3


@pytest.mark.parametrize(
    "tags",
    [
        [],                                   # GV-05 boş liste
        ["   "],                              # GV-06 boş EPC
        [""],
        ["E2000000000000000000000G"],         # GV-07 geçersiz hex
        [EPC_1, "NOT-HEX"],                   # tek geçersiz EPC tüm isteği reddeder
        ["E200 0000"],
        [123],
        [None],
        "E20000000000000000000001",           # liste değil
        None,
    ],
    ids=["empty-list", "blank", "empty-string", "bad-hex", "one-bad", "inner-space", "number", "null-item",
         "not-a-list", "null"],
)
def test_invalid_tags_return_422(lan_client: TestClient, tags) -> None:
    response = verify(lan_client, tags)

    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)


def test_missing_rfid_tags_returns_422(lan_client: TestClient) -> None:
    response = lan_client.post(VERIFY, json={"device_id": "GATE_01", "request_id": REQUEST_ID},
                               headers=DEVICE_HEADERS)

    assert response.status_code == 422


# --- request_id ---------------------------------------------------------------


@pytest.mark.parametrize(
    "request_id",
    ["abc", "", "550e8400-e29b-41d4-a716-44665544000", "550e8400e29b41d4a716446655440000",
     "{550e8400-e29b-41d4-a716-446655440000}", None, 5],
)
def test_invalid_request_id_returns_422(lan_client: TestClient, request_id) -> None:  # GV-08
    assert verify(lan_client, [EPC_1], request_id=request_id).status_code == 422


def test_request_id_is_echoed_exactly(lan_client: TestClient) -> None:  # GV-09
    upper = "550E8400-E29B-41D4-A716-446655440000"

    assert _ok(verify(lan_client, [EPC_1], request_id=upper))["request_id"] == upper
    assert _ok(verify(lan_client, [EPC_1]))["request_id"] == REQUEST_ID


# --- verify kayıt işlemi değildir ---------------------------------------------


def _snapshot(settings: Settings) -> tuple:
    with open_connection(settings.database_path) as conn:
        return (
            conn.execute("SELECT COUNT(*) FROM gate_events").fetchone()[0],
            [tuple(r) for r in conn.execute("SELECT * FROM loans ORDER BY id").fetchall()],
            [tuple(r) for r in conn.execute("SELECT * FROM devices").fetchall()],
            [tuple(r) for r in conn.execute("SELECT * FROM book_copies ORDER BY id").fetchall()],
        )


def test_verify_does_not_write_anything(lan_client: TestClient, seeded_settings: Settings) -> None:  # GV-10
    before = _snapshot(seeded_settings)

    _ok(verify(lan_client, [EPC_1, EPC_2, UNKNOWN_EPC]))

    assert _snapshot(seeded_settings) == before


# --- Değişikliklerin anında yansıması -----------------------------------------


def test_new_rfid_mapping_is_reflected_immediately(lan_client: TestClient, client: TestClient) -> None:  # GV-11
    new_epc = "E200000000000000000000AA"
    assert _ok(verify(lan_client, [new_epc]))["decision"] == "REVIEW"

    client.patch("/api/v1/copies/3/rfid", json={"rfid_epc": new_epc})

    body = _ok(verify(lan_client, [new_epc]))
    assert body["results"] == [{"rfid_epc": new_epc, "copy_id": 3, "book_title": "Sefiller",
                                "decision": "DENY", "reason": "NOT_BORROWED"}]
    # Eski EPC artık tanımsız.
    assert _ok(verify(lan_client, [EPC_3]))["decision"] == "REVIEW"


def test_overdue_unreturned_loan_is_still_allowed(lan_client: TestClient, clock: FakeClock) -> None:  # GV-12
    clock.advance(days=90)

    assert _ok(verify(lan_client, [EPC_1]))["decision"] == "ALLOW"


# --- Cihaz kimlik doğrulaması (SEC-01…SEC-04, SEC-09) -------------------------


def test_verify_works_from_lan_and_loopback(lan_client: TestClient, client: TestClient) -> None:  # SEC-09
    assert verify(lan_client, [EPC_1]).status_code == 200
    assert verify(client, [EPC_1]).status_code == 200


@pytest.mark.parametrize(
    "headers",
    [{}, {"X-Device-Key": "wrong"}, {"X-Device-Key": ""}, {"X-Device-Key": "TEST-DEVICE-KEY-NOT-SECRET"},
     {"X-Device-Key": "test-device-key-not-secre"}],
    ids=["missing", "wrong", "empty", "different-case", "prefix"],
)
def test_invalid_device_key_returns_401(lan_client: TestClient, headers: dict) -> None:  # SEC-01, SEC-02
    response = verify(lan_client, [EPC_1], headers=headers)

    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid device credentials"}


def test_device_id_not_matching_key_returns_401(lan_client: TestClient) -> None:  # SEC-03
    response = verify(lan_client, [EPC_1], device_id="GATE_02")

    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid device credentials"}


def test_unregistered_device_returns_401(lan_client: TestClient, seeded_settings: Settings) -> None:  # SEC-04
    with open_connection(seeded_settings.database_path) as conn:
        conn.execute("DELETE FROM devices WHERE id = 'GATE_01'")

    response = verify(lan_client, [EPC_1])

    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid device credentials"}


def test_wrong_key_is_rejected_before_body_validation(lan_client: TestClient) -> None:
    response = verify(lan_client, [], headers={"X-Device-Key": "wrong"})

    assert response.status_code == 401


def test_verify_is_post_only(lan_client: TestClient) -> None:
    assert lan_client.get(VERIFY, headers=DEVICE_HEADERS).status_code == 405
