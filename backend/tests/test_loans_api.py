"""Aşama 3: ödünç alma, iade ve ödünç listesi (docs/test-scenarios.md TS-04, TS-06, LN-01…LN-10)."""

import threading

import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.database import open_connection
from backend.app.errors import ConflictError
from backend.app.repositories import loans as loans_repo
from backend.app.services import loan_service
from backend.tests.conftest import FakeClock, TEST_START_TIME

BORROW = "/api/v1/loans/borrow"
RETURN = "/api/v1/loans/return"
LOANS = "/api/v1/loans"
LOAN_FIELDS = {"id", "member_id", "copy_id", "borrowed_at", "due_at", "returned_at"}
LIST_FIELDS = LOAN_FIELDS | {"member_name", "book_title", "barcode"}


def _is_borrowed(client: TestClient, barcode: str) -> bool:
    return client.get(f"/api/v1/copies/by-barcode/{barcode}").json()["is_borrowed"]


def _active_loan_count(settings: Settings, copy_id: int) -> int:
    with open_connection(settings.database_path) as conn:
        return conn.execute(
            "SELECT COUNT(*) FROM loans WHERE copy_id = ? AND returned_at IS NULL", (copy_id,)
        ).fetchone()[0]


# --- Ödünç alma ---------------------------------------------------------------


def test_borrow_creates_active_loan_with_14_day_due_date(client: TestClient) -> None:  # TS-04
    response = client.post(BORROW, json={"member_id": 1, "copy_id": 2})

    assert response.status_code == 201
    assert response.json() == {
        "id": 2, "member_id": 1, "copy_id": 2,
        "borrowed_at": "2026-12-02T10:00:00Z",
        "due_at": "2026-12-16T10:00:00Z",
        "returned_at": None,
    }
    assert _is_borrowed(client, "BK0002") is True


def test_borrow_uses_server_time_at_request(client: TestClient, clock: FakeClock) -> None:
    clock.advance(hours=5, minutes=30, seconds=15)

    body = client.post(BORROW, json={"member_id": 2, "copy_id": 3}).json()

    assert body["borrowed_at"] == "2026-12-02T15:30:15Z"
    assert body["due_at"] == "2026-12-16T15:30:15Z"


def test_borrow_with_inactive_member_returns_400(client: TestClient, seeded_settings: Settings) -> None:  # LN-01
    response = client.post(BORROW, json={"member_id": 3, "copy_id": 2})

    assert response.status_code == 400
    assert isinstance(response.json()["detail"], str)
    assert _active_loan_count(seeded_settings, 2) == 0


def test_borrow_already_borrowed_copy_returns_409(client: TestClient, seeded_settings: Settings) -> None:  # LN-02
    response = client.post(BORROW, json={"member_id": 2, "copy_id": 1})

    assert response.status_code == 409
    assert _active_loan_count(seeded_settings, 1) == 1


def test_borrow_with_missing_member_returns_404(client: TestClient) -> None:  # LN-03
    assert client.post(BORROW, json={"member_id": 999, "copy_id": 2}).status_code == 404


def test_borrow_with_missing_copy_returns_404(client: TestClient) -> None:  # LN-04
    assert client.post(BORROW, json={"member_id": 1, "copy_id": 999}).status_code == 404


def test_borrow_not_found_is_checked_before_inactive_member(client: TestClient) -> None:
    assert client.post(BORROW, json={"member_id": 3, "copy_id": 999}).status_code == 404


def test_borrow_inactive_member_is_checked_before_active_loan(client: TestClient) -> None:
    assert client.post(BORROW, json={"member_id": 3, "copy_id": 1}).status_code == 400


def test_member_deactivated_later_cannot_borrow(client: TestClient) -> None:
    client.patch("/api/v1/members/2", json={"is_active": False})

    assert client.post(BORROW, json={"member_id": 2, "copy_id": 2}).status_code == 400


def test_member_can_borrow_multiple_copies(client: TestClient) -> None:
    assert client.post(BORROW, json={"member_id": 1, "copy_id": 2}).status_code == 201
    assert client.post(BORROW, json={"member_id": 1, "copy_id": 3}).status_code == 201


@pytest.mark.parametrize(
    "payload",
    [{}, {"member_id": 1}, {"copy_id": 2}, {"member_id": "abc", "copy_id": 2}, {"member_id": 1, "copy_id": None}],
)
def test_borrow_invalid_payload_returns_422(client: TestClient, payload: dict) -> None:
    assert client.post(BORROW, json=payload).status_code == 422


# --- İade ---------------------------------------------------------------------


def test_return_sets_returned_at_to_server_time(client: TestClient, clock: FakeClock) -> None:  # TS-06
    clock.advance(days=1)

    response = client.post(RETURN, json={"copy_id": 1})

    assert response.status_code == 200
    assert response.json() == {
        "id": 1, "member_id": 1, "copy_id": 1,
        "borrowed_at": "2026-12-01T15:00:00Z",
        "due_at": "2026-12-15T15:00:00Z",
        "returned_at": "2026-12-03T10:00:00Z",
    }
    assert _is_borrowed(client, "BK0001") is False


def test_return_without_active_loan_returns_409(client: TestClient) -> None:  # LN-05
    assert client.post(RETURN, json={"copy_id": 2}).status_code == 409


def test_return_twice_returns_409_second_time(client: TestClient) -> None:
    assert client.post(RETURN, json={"copy_id": 1}).status_code == 200
    assert client.post(RETURN, json={"copy_id": 1}).status_code == 409


def test_return_missing_copy_returns_404(client: TestClient) -> None:  # LN-06
    assert client.post(RETURN, json={"copy_id": 999}).status_code == 404


def test_overdue_loan_is_still_active_and_can_be_returned(client: TestClient, clock: FakeClock) -> None:
    clock.advance(days=60)  # son iade tarihi çoktan geçti

    assert _is_borrowed(client, "BK0001") is True
    assert client.post(BORROW, json={"member_id": 2, "copy_id": 1}).status_code == 409
    assert client.post(RETURN, json={"copy_id": 1}).status_code == 200


@pytest.mark.parametrize("payload", [{}, {"copy_id": "x"}, {"copy_id": None}])
def test_return_invalid_payload_returns_422(client: TestClient, payload: dict) -> None:
    assert client.post(RETURN, json=payload).status_code == 422


def test_borrow_return_borrow_same_copy(client: TestClient, clock: FakeClock) -> None:  # LN-07
    assert client.post(RETURN, json={"copy_id": 1}).status_code == 200
    clock.advance(hours=1)
    response = client.post(BORROW, json={"member_id": 2, "copy_id": 1})

    assert response.status_code == 201
    assert response.json()["member_id"] == 2
    assert response.json()["returned_at"] is None
    assert _is_borrowed(client, "BK0001") is True


def test_rfid_binding_follows_loan_state(client: TestClient) -> None:  # LN-09 + CR-09
    client.post(BORROW, json={"member_id": 1, "copy_id": 2})
    assert client.patch("/api/v1/copies/2/rfid", json={"rfid_epc": "E200000000000000000000AA"}).status_code == 409

    client.post(RETURN, json={"copy_id": 2})
    assert client.patch("/api/v1/copies/2/rfid", json={"rfid_epc": "E200000000000000000000AA"}).status_code == 200


# --- Ödünç listesi ------------------------------------------------------------


def test_list_loans_includes_active_and_returned_newest_first(client: TestClient, clock: FakeClock) -> None:  # LN-08
    client.post(BORROW, json={"member_id": 2, "copy_id": 2})  # 2026-12-02T10:00:00Z
    clock.advance(hours=1)
    client.post(RETURN, json={"copy_id": 2})
    clock.advance(hours=1)
    client.post(BORROW, json={"member_id": 1, "copy_id": 4})  # 2026-12-02T12:00:00Z

    response = client.get(LOANS)

    assert response.status_code == 200
    loans = response.json()
    assert isinstance(loans, list)
    assert all(set(loan) == LIST_FIELDS for loan in loans)
    assert [(l["copy_id"], l["borrowed_at"]) for l in loans] == [
        (4, "2026-12-02T12:00:00Z"),
        (2, "2026-12-02T10:00:00Z"),
        (1, "2026-12-01T15:00:00Z"),
    ]
    returned = loans[1]
    assert returned["returned_at"] == "2026-12-02T11:00:00Z"
    assert returned["member_name"] == "Test Öğrenci 2"
    assert returned["book_title"] == "1984"
    assert returned["barcode"] == "BK0002"
    assert loans[2]["member_name"] == "Test Öğrenci"
    assert loans[2]["book_title"] == "Suç ve Ceza"
    assert loans[2]["returned_at"] is None


def test_list_loans_after_seed_has_single_active_loan(client: TestClient) -> None:
    loans = client.get(LOANS).json()

    assert len(loans) == 1
    assert loans[0]["copy_id"] == 1
    assert loans[0]["returned_at"] is None


def test_loans_have_no_delete_endpoint(client: TestClient) -> None:  # CR-18
    assert client.delete(LOANS).status_code == 405


# --- Eşzamanlılık ve veri bütünlüğü (LN-10) -----------------------------------


def test_concurrent_borrows_create_single_active_loan(seeded_settings: Settings) -> None:
    attempts = 8
    barrier = threading.Barrier(attempts)
    results: list[str] = []
    lock = threading.Lock()

    def worker(member_id: int) -> None:
        with open_connection(seeded_settings.database_path) as conn:
            barrier.wait()
            try:
                loan_service.borrow(conn, member_id=member_id, copy_id=2, now=TEST_START_TIME)
                outcome = "created"
            except ConflictError:
                outcome = "conflict"
        with lock:
            results.append(outcome)

    threads = [threading.Thread(target=worker, args=(1 + i % 2,)) for i in range(attempts)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(results) == ["conflict"] * (attempts - 1) + ["created"]
    assert _active_loan_count(seeded_settings, 2) == 1


def test_unique_index_violation_is_reported_as_conflict(
    seeded_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Uygulama kontrolü atlansa bile veritabanındaki one_active_loan index'i ikinci aktif ödüncü durdurur.
    monkeypatch.setattr(loans_repo, "get_active_loan", lambda conn, copy_id: None)

    with open_connection(seeded_settings.database_path) as conn:
        with pytest.raises(ConflictError):
            loan_service.borrow(conn, member_id=2, copy_id=1, now=TEST_START_TIME)

    assert _active_loan_count(seeded_settings, 1) == 1


def test_failed_borrow_leaves_no_partial_data(seeded_settings: Settings) -> None:
    with open_connection(seeded_settings.database_path) as conn:
        before = conn.execute("SELECT COUNT(*) FROM loans").fetchone()[0]
        with pytest.raises(ConflictError):
            loan_service.borrow(conn, member_id=2, copy_id=1, now=TEST_START_TIME)
        assert not conn.in_transaction
        assert conn.execute("SELECT COUNT(*) FROM loans").fetchone()[0] == before


def test_loans_survive_new_connection(client: TestClient, seeded_settings: Settings) -> None:  # DB-06 (kısmi)
    client.post(BORROW, json={"member_id": 1, "copy_id": 3})

    with open_connection(seeded_settings.database_path) as conn:
        row = conn.execute("SELECT member_id FROM loans WHERE copy_id = 3 AND returned_at IS NULL").fetchone()
    assert row["member_id"] == 1
