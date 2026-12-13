"""Kitap ve fiziksel kopya iş kuralları.

Kontrol + yazma adımları tek transaction içinde yapılır; böylece örneğin bir RFID bağlama
işlemi, aynı anda gerçekleşen bir ödünç işlemiyle yarışamaz.
"""

import sqlite3
from typing import Any

from backend.app.database import transaction
from backend.app.errors import ConflictError, NotFoundError
from backend.app.repositories import books as books_repo
from backend.app.repositories import copies as copies_repo
from backend.app.repositories import loans as loans_repo
from backend.app.schemas.books import Book, BookCreate, Copy


def list_books(conn: sqlite3.Connection) -> list[Book]:
    return [Book.model_validate(dict(row)) for row in books_repo.list_books(conn)]


def create_book(conn: sqlite3.Connection, data: BookCreate) -> Book:
    with transaction(conn):
        book_id = books_repo.insert_book(conn, data.title, data.author, data.isbn)
        row = books_repo.get_book(conn, book_id)
    return Book.model_validate(dict(row))


def update_book(conn: sqlite3.Connection, book_id: int, changes: dict[str, Any]) -> Book:
    with transaction(conn):
        if books_repo.get_book(conn, book_id) is None:
            raise NotFoundError("Book not found")
        books_repo.update_book(conn, book_id, changes)
        row = books_repo.get_book(conn, book_id)
    return Book.model_validate(dict(row))


def list_copies(conn: sqlite3.Connection) -> list[Copy]:
    return [Copy.model_validate(dict(row)) for row in copies_repo.list_copies(conn)]


def get_copy_by_barcode(conn: sqlite3.Connection, barcode: str) -> Copy:
    row = copies_repo.get_copy_by_barcode(conn, barcode.strip())
    if row is None:
        raise NotFoundError("Copy not found")
    return Copy.model_validate(dict(row))


def create_copy(conn: sqlite3.Connection, book_id: int, barcode: str) -> Copy:
    with transaction(conn):
        if books_repo.get_book(conn, book_id) is None:
            raise NotFoundError("Book not found")
        if copies_repo.get_copy_by_barcode(conn, barcode) is not None:
            raise ConflictError("Barcode is already in use")
        copy_id = copies_repo.insert_copy(conn, book_id, barcode)
        row = copies_repo.get_copy(conn, copy_id)
    return Copy.model_validate(dict(row))


def bind_rfid(conn: sqlite3.Connection, copy_id: int, rfid_epc: str) -> Copy:
    """Kopyaya EPC bağlar. rfid_epc daha önce normalize edilmiş olmalıdır."""
    with transaction(conn):
        current = copies_repo.get_copy(conn, copy_id)
        if current is None:
            raise NotFoundError("Copy not found")
        if current["rfid_epc"] == rfid_epc:
            # Aynı değer tekrar gönderildi: eşleme değişmiyor, ödünçte olsa bile sorun yok.
            return Copy.model_validate(dict(current))
        if loans_repo.has_active_loan(conn, copy_id):
            raise ConflictError("RFID mapping of a borrowed copy cannot be changed")
        if copies_repo.get_copy_by_epc(conn, rfid_epc) is not None:
            raise ConflictError("EPC is already bound to another copy")
        copies_repo.update_copy_rfid(conn, copy_id, rfid_epc)
        row = copies_repo.get_copy(conn, copy_id)
    return Copy.model_validate(dict(row))
