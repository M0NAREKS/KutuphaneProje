"""books tablosu için SQL erişimi."""

import sqlite3
from typing import Any

# PATCH ile değiştirilebilecek sütunlar. SQL'e yalnız bu sabit adlar girer; değerler parametredir.
UPDATABLE_COLUMNS = ("title", "author", "isbn")


def list_books(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute("SELECT id, title, author, isbn FROM books ORDER BY id").fetchall()


def get_book(conn: sqlite3.Connection, book_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT id, title, author, isbn FROM books WHERE id = ?", (book_id,)).fetchone()


def insert_book(conn: sqlite3.Connection, title: str, author: str, isbn: str | None) -> int:
    cursor = conn.execute("INSERT INTO books (title, author, isbn) VALUES (?, ?, ?)", (title, author, isbn))
    return int(cursor.lastrowid)


def update_book(conn: sqlite3.Connection, book_id: int, changes: dict[str, Any]) -> None:
    columns = [column for column in UPDATABLE_COLUMNS if column in changes]
    if not columns:
        return
    assignments = ", ".join(f"{column} = ?" for column in columns)
    params = [changes[column] for column in columns] + [book_id]
    conn.execute(f"UPDATE books SET {assignments} WHERE id = ?", params)
