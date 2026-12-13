"""Aşama 2: fiziksel kopya ve RFID bağlama uçları (docs/test-scenarios.md CR-05…CR-12)."""

from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.database import open_connection

COPIES = "/api/v1/copies"
COPY_FIELDS = {"id", "book_id", "title", "author", "isbn", "barcode", "rfid_epc", "is_borrowed"}


def test_list_copies_returns_seed_copies(client: TestClient) -> None:
    response = client.get(COPIES)

    assert response.status_code == 200
    copies = response.json()
    assert isinstance(copies, list)
    assert set(copies[0]) == COPY_FIELDS
    assert [(c["id"], c["barcode"], c["rfid_epc"], c["is_borrowed"]) for c in copies] == [
        (1, "BK0001", "E20000000000000000000001", True),
        (2, "BK0002", "E20000000000000000000002", False),
        (3, "BK0003", "E20000000000000000000003", False),
        (4, "BK0004", "E20000000000000000000004", False),
    ]
    assert copies[0]["title"] == "Suç ve Ceza"
    assert copies[0]["author"] == "Fyodor Dostoyevski"


def test_is_borrowed_is_a_real_json_boolean(client: TestClient) -> None:
    copies = client.get(COPIES).json()

    assert all(type(c["is_borrowed"]) is bool for c in copies)


def test_create_copy_returns_201_without_rfid(client: TestClient) -> None:
    response = client.post(COPIES, json={"book_id": 2, "barcode": " BK0005 "})

    assert response.status_code == 201
    assert response.json() == {
        "id": 5, "book_id": 2, "title": "1984", "author": "George Orwell", "isbn": None,
        "barcode": "BK0005", "rfid_epc": None, "is_borrowed": False,
    }


def test_create_copy_with_existing_barcode_returns_409(client: TestClient) -> None:  # CR-05
    response = client.post(COPIES, json={"book_id": 2, "barcode": "BK0001"})

    assert response.status_code == 409
    assert isinstance(response.json()["detail"], str)


def test_create_copy_for_missing_book_returns_404(client: TestClient) -> None:  # CR-06
    assert client.post(COPIES, json={"book_id": 999, "barcode": "BK0099"}).status_code == 404


@pytest.mark.parametrize(
    "payload",
    [{"book_id": 1}, {"barcode": "BK0099"}, {"book_id": 1, "barcode": "  "}, {"book_id": "x", "barcode": "B"}],
)
def test_create_copy_invalid_payload_returns_422(client: TestClient, payload: dict) -> None:
    assert client.post(COPIES, json=payload).status_code == 422


def test_get_copy_by_barcode(client: TestClient) -> None:  # CR-07
    response = client.get(f"{COPIES}/by-barcode/BK0002")

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == 2
    assert body["is_borrowed"] is False
    assert body["title"] == "1984"


def test_get_copy_by_unknown_barcode_returns_404(client: TestClient) -> None:  # CR-08
    assert client.get(f"{COPIES}/by-barcode/NOPE").status_code == 404


@pytest.mark.parametrize("barcode", ["SECTION/A", ".."])
def test_lookup_copy_with_reserved_url_characters(client: TestClient, barcode: str) -> None:
    created = client.post(COPIES, json={"book_id": 1, "barcode": barcode})
    assert created.status_code == 201

    response = client.get(f"{COPIES}/by-barcode", params={"barcode": barcode})
    assert response.status_code == 200
    assert response.json() == created.json()
    if "/" in barcode:
        response = client.get(f"{COPIES}/by-barcode/{quote(barcode, safe='')}")
        assert response.status_code == 200
        assert response.json() == created.json()


def test_barcode_lookup_is_not_vulnerable_to_sql_injection(client: TestClient) -> None:  # SEC-10
    response = client.get(f"{COPIES}/by-barcode/BK0001' OR '1'='1")

    assert response.status_code == 404
    assert len(client.get(COPIES).json()) == 4


def test_bind_rfid_to_borrowed_copy_returns_409(client: TestClient) -> None:  # CR-09
    response = client.patch(f"{COPIES}/1/rfid", json={"rfid_epc": "E200000000000000000000AA"})

    assert response.status_code == 409
    assert client.get(f"{COPIES}/by-barcode/BK0001").json()["rfid_epc"] == "E20000000000000000000001"


def test_resending_same_rfid_to_borrowed_copy_is_not_a_change(client: TestClient) -> None:
    response = client.patch(f"{COPIES}/1/rfid", json={"rfid_epc": "e20000000000000000000001"})

    assert response.status_code == 200
    assert response.json()["rfid_epc"] == "E20000000000000000000001"


def test_bind_rfid_already_used_by_other_copy_returns_409(client: TestClient) -> None:  # CR-10
    response = client.patch(f"{COPIES}/2/rfid", json={"rfid_epc": "E20000000000000000000003"})

    assert response.status_code == 409
    assert client.get(f"{COPIES}/by-barcode/BK0002").json()["rfid_epc"] == "E20000000000000000000002"


def test_bind_rfid_to_missing_copy_returns_404(client: TestClient) -> None:  # CR-11
    assert client.patch(f"{COPIES}/999/rfid", json={"rfid_epc": "E200000000000000000000AA"}).status_code == 404


def test_bind_rfid_normalizes_epc(client: TestClient) -> None:  # CR-12
    response = client.patch(f"{COPIES}/2/rfid", json={"rfid_epc": "  e200000000000000000000aa "})

    assert response.status_code == 200
    assert response.json()["rfid_epc"] == "E200000000000000000000AA"
    assert response.json()["id"] == 2


def test_bind_rfid_to_new_copy_without_tag(client: TestClient) -> None:
    copy_id = client.post(COPIES, json={"book_id": 4, "barcode": "BK0005"}).json()["id"]

    response = client.patch(f"{COPIES}/{copy_id}/rfid", json={"rfid_epc": "E20000000000000000000005"})

    assert response.status_code == 200
    assert response.json()["rfid_epc"] == "E20000000000000000000005"


@pytest.mark.parametrize(
    "payload",
    [{"rfid_epc": ""}, {"rfid_epc": "   "}, {"rfid_epc": "E2000000000000000000000G"}, {"rfid_epc": None}, {}],
    ids=["empty", "blank", "non-hex", "null-unbind-not-supported", "missing"],
)
def test_bind_rfid_invalid_payload_returns_422(client: TestClient, payload: dict) -> None:
    assert client.patch(f"{COPIES}/2/rfid", json=payload).status_code == 422


def test_rfid_binding_allowed_after_copy_is_returned(client: TestClient, seeded_settings: Settings) -> None:
    with open_connection(seeded_settings.database_path) as conn:
        conn.execute("UPDATE loans SET returned_at = ? WHERE copy_id = 1", ("2026-12-02T10:00:00Z",))

    response = client.patch(f"{COPIES}/1/rfid", json={"rfid_epc": "E200000000000000000000AA"})

    assert response.status_code == 200
    assert response.json()["is_borrowed"] is False


def test_is_borrowed_is_derived_from_active_loan(client: TestClient, seeded_settings: Settings) -> None:
    with open_connection(seeded_settings.database_path) as conn:
        conn.execute(
            "INSERT INTO loans (copy_id, member_id, borrowed_at, due_at, returned_at) VALUES (?, ?, ?, ?, ?)",
            (3, 2, "2026-12-02T10:00:00Z", "2026-12-16T10:00:00Z", None),
        )

    assert client.get(f"{COPIES}/by-barcode/BK0003").json()["is_borrowed"] is True


def test_copy_has_no_delete_endpoint(client: TestClient) -> None:  # CR-18
    assert client.delete(f"{COPIES}/1/rfid").status_code == 405
