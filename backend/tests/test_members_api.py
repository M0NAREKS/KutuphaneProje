"""Aşama 2: üye uçları (docs/test-scenarios.md CR-13…CR-17)."""

from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

MEMBERS = "/api/v1/members"


def test_list_members_returns_seed_members(client: TestClient) -> None:
    response = client.get(MEMBERS)

    assert response.status_code == 200
    assert response.json() == [
        {"id": 1, "full_name": "Test Öğrenci", "card_uid": "MEM0001", "is_active": True},
        {"id": 2, "full_name": "Test Öğrenci 2", "card_uid": "MEM0002", "is_active": True},
        {"id": 3, "full_name": "Pasif Üye", "card_uid": "MEM0003", "is_active": False},
    ]


def test_create_member_trims_card_uid(client: TestClient) -> None:  # CR-13
    response = client.post(MEMBERS, json={"full_name": " Yeni Üye ", "card_uid": "  MEM0009 ", "is_active": True})

    assert response.status_code == 201
    assert response.json() == {"id": 4, "full_name": "Yeni Üye", "card_uid": "MEM0009", "is_active": True}


def test_create_member_with_existing_card_after_trim_returns_409(client: TestClient) -> None:  # CR-14
    response = client.post(MEMBERS, json={"full_name": "Kopya", "card_uid": " MEM0001", "is_active": True})

    assert response.status_code == 409
    assert len(client.get(MEMBERS).json()) == 3


@pytest.mark.parametrize(
    "payload",
    [
        {"full_name": "A", "card_uid": "   ", "is_active": True},
        {"full_name": "", "card_uid": "MEM0010", "is_active": True},
        {"full_name": "A", "card_uid": "MEM0010"},
        {"full_name": "A", "card_uid": "MEM0010", "is_active": "yes"},
        {"full_name": "A", "card_uid": "MEM0010", "is_active": 1},
        {"full_name": "A", "card_uid": "MEM0010", "is_active": None},
    ],
)
def test_create_member_invalid_payload_returns_422(client: TestClient, payload: dict) -> None:
    assert client.post(MEMBERS, json=payload).status_code == 422


def test_patch_member_toggles_active(client: TestClient) -> None:  # CR-15
    response = client.patch(f"{MEMBERS}/3", json={"is_active": True})

    assert response.status_code == 200
    assert response.json() == {"id": 3, "full_name": "Pasif Üye", "card_uid": "MEM0003", "is_active": True}


def test_patch_member_updates_name_and_trimmed_card(client: TestClient) -> None:
    response = client.patch(f"{MEMBERS}/2", json={"full_name": "İkinci Öğrenci", "card_uid": " MEM0022 "})

    assert response.status_code == 200
    assert response.json()["full_name"] == "İkinci Öğrenci"
    assert response.json()["card_uid"] == "MEM0022"
    assert client.get(f"{MEMBERS}/by-card/MEM0022").json()["id"] == 2


def test_patch_member_card_taken_by_other_member_returns_409(client: TestClient) -> None:
    response = client.patch(f"{MEMBERS}/2", json={"card_uid": "MEM0001"})

    assert response.status_code == 409


def test_patch_member_with_own_card_is_allowed(client: TestClient) -> None:
    response = client.patch(f"{MEMBERS}/2", json={"card_uid": "MEM0002"})

    assert response.status_code == 200


@pytest.mark.parametrize(
    "payload",
    [{"full_name": None}, {"card_uid": None}, {"is_active": None}, {"card_uid": "  "}, {"is_active": "false"}],
)
def test_patch_member_invalid_values_return_422(client: TestClient, payload: dict) -> None:
    assert client.patch(f"{MEMBERS}/1", json=payload).status_code == 422


def test_patch_missing_member_returns_404(client: TestClient) -> None:
    assert client.patch(f"{MEMBERS}/999", json={"is_active": False}).status_code == 404


def test_get_member_by_card(client: TestClient) -> None:  # CR-16
    response = client.get(f"{MEMBERS}/by-card/MEM0002")

    assert response.status_code == 200
    assert response.json() == {"id": 2, "full_name": "Test Öğrenci 2", "card_uid": "MEM0002", "is_active": True}


def test_get_member_by_card_trims_uid(client: TestClient) -> None:
    response = client.get(f"{MEMBERS}/by-card/%20MEM0002%20")

    assert response.status_code == 200
    assert response.json()["id"] == 2


def test_get_member_by_unknown_card_returns_404(client: TestClient) -> None:  # CR-17
    assert client.get(f"{MEMBERS}/by-card/NOPE").status_code == 404


@pytest.mark.parametrize("card_uid", ["SECTION/A", ".."])
def test_lookup_member_with_reserved_url_characters(client: TestClient, card_uid: str) -> None:
    created = client.post(MEMBERS, json={"full_name": "Yeni Üye", "card_uid": card_uid, "is_active": True})
    assert created.status_code == 201

    response = client.get(f"{MEMBERS}/by-card", params={"card_uid": card_uid})
    assert response.status_code == 200
    assert response.json() == created.json()
    if "/" in card_uid:
        response = client.get(f"{MEMBERS}/by-card/{quote(card_uid, safe='')}")
        assert response.status_code == 200
        assert response.json() == created.json()


def test_member_has_no_delete_endpoint(client: TestClient) -> None:  # CR-18
    assert client.delete(f"{MEMBERS}/1").status_code == 405
