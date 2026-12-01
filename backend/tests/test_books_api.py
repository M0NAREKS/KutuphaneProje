"""Aşama 2: kitap uçları (docs/test-scenarios.md CR-01…CR-04)."""

import pytest
from fastapi.testclient import TestClient

BOOKS = "/api/v1/books"


def test_list_books_returns_seed_books_as_array(client: TestClient) -> None:
    response = client.get(BOOKS)

    assert response.status_code == 200
    books = response.json()
    assert isinstance(books, list)
    assert [(b["id"], b["title"]) for b in books] == [
        (1, "Suç ve Ceza"), (2, "1984"), (3, "Sefiller"), (4, "Simyacı"),
    ]
    assert set(books[0]) == {"id", "title", "author", "isbn"}
    assert books[0]["isbn"] is None


def test_create_book_returns_201_and_record(client: TestClient) -> None:  # CR-01
    response = client.post(BOOKS, json={"title": "Kürk Mantolu Madonna", "author": "Sabahattin Ali",
                                        "isbn": "9789753638029"})

    assert response.status_code == 201
    body = response.json()
    assert body == {"id": 5, "title": "Kürk Mantolu Madonna", "author": "Sabahattin Ali",
                    "isbn": "9789753638029"}
    assert body in client.get(BOOKS).json()


def test_create_book_trims_text_and_allows_missing_isbn(client: TestClient) -> None:
    response = client.post(BOOKS, json={"title": "  Title  ", "author": " Author "})

    assert response.status_code == 201
    assert response.json()["title"] == "Title"
    assert response.json()["author"] == "Author"
    assert response.json()["isbn"] is None


def test_create_book_blank_isbn_is_stored_as_null(client: TestClient) -> None:
    response = client.post(BOOKS, json={"title": "T", "author": "A", "isbn": "   "})

    assert response.status_code == 201
    assert response.json()["isbn"] is None


def test_isbn_does_not_have_to_be_unique(client: TestClient) -> None:
    payload = {"title": "Aynı Kitap", "author": "Yazar", "isbn": "9780000000001"}

    assert client.post(BOOKS, json=payload).status_code == 201
    assert client.post(BOOKS, json=payload).status_code == 201


@pytest.mark.parametrize(
    "payload",
    [
        {"title": "", "author": "A"},  # CR-02
        {"title": "   ", "author": "A"},
        {"title": "T", "author": ""},
        {"author": "A"},
        {"title": "T"},
        {"title": None, "author": "A"},
        {"title": 123, "author": "A"},
    ],
)
def test_create_book_invalid_payload_returns_422(client: TestClient, payload: dict) -> None:
    response = client.post(BOOKS, json=payload)

    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)


def test_patch_book_changes_only_sent_fields(client: TestClient) -> None:  # CR-03
    response = client.patch(f"{BOOKS}/2", json={"isbn": "9780451524935"})

    assert response.status_code == 200
    assert response.json() == {"id": 2, "title": "1984", "author": "George Orwell", "isbn": "9780451524935"}


def test_patch_book_can_clear_isbn(client: TestClient) -> None:
    client.patch(f"{BOOKS}/2", json={"isbn": "9780451524935"})

    response = client.patch(f"{BOOKS}/2", json={"isbn": None})

    assert response.status_code == 200
    assert response.json()["isbn"] is None


def test_patch_book_updates_title_and_author(client: TestClient) -> None:
    response = client.patch(f"{BOOKS}/3", json={"title": " Les Misérables ", "author": "V. Hugo"})

    assert response.status_code == 200
    assert response.json()["title"] == "Les Misérables"
    assert response.json()["author"] == "V. Hugo"
    assert response.json() in client.get(BOOKS).json()


def test_patch_book_with_empty_body_returns_current_record(client: TestClient) -> None:
    response = client.patch(f"{BOOKS}/1", json={})

    assert response.status_code == 200
    assert response.json()["title"] == "Suç ve Ceza"


@pytest.mark.parametrize("payload", [{"title": None}, {"author": None}, {"title": ""}, {"author": "  "}])
def test_patch_book_rejects_null_or_blank_required_fields(client: TestClient, payload: dict) -> None:
    response = client.patch(f"{BOOKS}/1", json=payload)

    assert response.status_code == 422


def test_patch_missing_book_returns_404(client: TestClient) -> None:  # CR-04
    response = client.patch(f"{BOOKS}/999", json={"title": "X"})

    assert response.status_code == 404
    assert isinstance(response.json()["detail"], str)


def test_patch_book_with_non_integer_id_returns_422(client: TestClient) -> None:
    assert client.patch(f"{BOOKS}/abc", json={"title": "X"}).status_code == 422


def test_book_has_no_delete_endpoint(client: TestClient) -> None:  # CR-18
    assert client.delete(f"{BOOKS}/1").status_code == 405
