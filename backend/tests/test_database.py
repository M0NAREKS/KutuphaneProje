"""Aşama 1: veritabanı bağlantısı ve transaction yönetimi testleri."""

import sqlite3
from pathlib import Path

import pytest

from backend.app.database import connect, open_connection, transaction


def test_connect_creates_missing_parent_directory(tmp_path: Path) -> None:
    database_path = tmp_path / "nested" / "dir" / "library.db"

    with open_connection(database_path):
        pass

    assert database_path.is_file()


def test_foreign_keys_enabled_on_every_connection(tmp_path: Path) -> None:
    database_path = tmp_path / "library.db"

    for _ in range(3):
        with open_connection(database_path) as conn:
            assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_rows_support_access_by_column_name(tmp_path: Path) -> None:
    with open_connection(tmp_path / "library.db") as conn:
        row = conn.execute("SELECT 1 AS answer").fetchone()

    assert row["answer"] == 1


def test_connection_is_not_left_in_transaction(tmp_path: Path) -> None:
    with open_connection(tmp_path / "library.db") as conn:
        conn.execute("CREATE TABLE items (id INTEGER PRIMARY KEY)")
        assert not conn.in_transaction


def test_transaction_commits_on_success(tmp_path: Path) -> None:
    database_path = tmp_path / "library.db"
    with open_connection(database_path) as conn:
        conn.execute("CREATE TABLE items (id INTEGER PRIMARY KEY)")
        with transaction(conn):
            conn.execute("INSERT INTO items (id) VALUES (?)", (1,))
        assert not conn.in_transaction

    # Yeni bağlantıda da görünmeli (gerçekten diske yazıldı).
    with open_connection(database_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 1


def test_transaction_rolls_back_on_error(tmp_path: Path) -> None:
    database_path = tmp_path / "library.db"
    with open_connection(database_path) as conn:
        conn.execute("CREATE TABLE items (id INTEGER PRIMARY KEY)")
        with pytest.raises(sqlite3.IntegrityError):
            with transaction(conn):
                conn.execute("INSERT INTO items (id) VALUES (?)", (1,))
                conn.execute("INSERT INTO items (id) VALUES (?)", (1,))
        assert not conn.in_transaction
        assert conn.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 0


def test_open_connection_closes_connection(tmp_path: Path) -> None:
    with open_connection(tmp_path / "library.db") as conn:
        pass

    with pytest.raises(sqlite3.ProgrammingError):
        conn.execute("SELECT 1")


def test_connect_returns_usable_connection(tmp_path: Path) -> None:
    conn = connect(tmp_path / "library.db")
    try:
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    finally:
        conn.close()
