"""Aşama 1: şema oluşturma (init_db) ve veri bütünlüğü kuralları testleri."""

import sqlite3
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings, get_settings, load_settings
from backend.app.database import open_connection
from backend.app.main import create_app
from backend.scripts import init_db as init_db_script
from backend.scripts.init_db import init_db
from backend.tests.conftest import DEVICE_HEADERS, LAN_CLIENT

EXPECTED_TABLES = {"books", "book_copies", "members", "loans", "devices", "gate_events"}

NOW = "2026-12-01T15:00:00Z"
DUE = "2026-12-15T15:00:00Z"


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    database_path = tmp_path / "library.db"
    init_db(database_path)
    with open_connection(database_path) as connection:
        yield connection


def _insert_book_and_copy(conn: sqlite3.Connection, copy_id: int = 1) -> None:
    conn.execute(
        "INSERT INTO books (id, title, author, isbn) VALUES (?, ?, ?, ?)",
        (copy_id, f"Book {copy_id}", "Author", None),
    )
    conn.execute(
        "INSERT INTO book_copies (id, book_id, barcode, rfid_epc) VALUES (?, ?, ?, ?)",
        (copy_id, copy_id, f"BK{copy_id:04d}", None),
    )


def _insert_member(conn: sqlite3.Connection, member_id: int = 1) -> None:
    conn.execute(
        "INSERT INTO members (id, full_name, card_uid, is_active) VALUES (?, ?, ?, ?)",
        (member_id, f"Member {member_id}", f"MEM{member_id:04d}", 1),
    )


def _insert_loan(conn: sqlite3.Connection, copy_id: int, member_id: int, returned_at: str | None) -> None:
    conn.execute(
        "INSERT INTO loans (copy_id, member_id, borrowed_at, due_at, returned_at) VALUES (?, ?, ?, ?, ?)",
        (copy_id, member_id, NOW, DUE, returned_at),
    )


def _insert_device(conn: sqlite3.Connection, device_id: str = "GATE_01", reader_mode: str = "MOCK") -> None:
    conn.execute(
        "INSERT INTO devices (id, name, last_seen_at, reader_mode) VALUES (?, ?, ?, ?)",
        (device_id, "Gate", None, reader_mode),
    )


# --- Şema ---------------------------------------------------------------------


def test_init_db_creates_all_tables(conn: sqlite3.Connection) -> None:
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()

    assert EXPECTED_TABLES <= {row["name"] for row in rows}


def test_one_active_loan_index_is_unique_and_partial(conn: sqlite3.Connection) -> None:
    indexes = {row["name"]: row for row in conn.execute("PRAGMA index_list('loans')").fetchall()}

    assert "one_active_loan" in indexes
    assert indexes["one_active_loan"]["unique"] == 1
    assert indexes["one_active_loan"]["partial"] == 1
    sql = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'index' AND name = 'one_active_loan'"
    ).fetchone()["sql"]
    assert "returned_at IS NULL" in sql


def test_init_db_is_idempotent_and_keeps_data(tmp_path: Path) -> None:
    database_path = tmp_path / "library.db"
    init_db(database_path)
    with open_connection(database_path) as conn:
        _insert_book_and_copy(conn)

    init_db(database_path)
    init_db(database_path)

    with open_connection(database_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM books").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM book_copies").fetchone()[0] == 1


def test_init_db_cli_uses_env_file(test_env_file: Path, test_settings: Settings) -> None:
    init_db_script.main(["--env-file", str(test_env_file)])
    init_db_script.main(["--env-file", str(test_env_file)])

    assert test_settings.database_path.is_file()
    with open_connection(test_settings.database_path) as conn:
        rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    assert EXPECTED_TABLES <= {row["name"] for row in rows}


def test_init_db_cli_can_register_configured_device(test_env_file: Path) -> None:
    settings_text = test_env_file.read_text(encoding="utf-8")
    test_env_file.write_text(settings_text.replace("GATE_01", "SIDE_GATE"), encoding="utf-8")
    settings = load_settings(test_env_file)
    init_args = ["--env-file", str(test_env_file), "--register-device"]

    init_db_script.main(init_args)
    app = create_app(frontend_dir=None)
    app.dependency_overrides[get_settings] = lambda: replace(settings, staff_auth_mode="secure")
    with TestClient(app, base_url="https://192.168.1.5", client=LAN_CLIENT) as device:
        heartbeat = device.post("/api/v1/devices/heartbeat", headers=DEVICE_HEADERS,
                                json={"device_id": "SIDE_GATE", "reader_mode": "REAL"})
        assert heartbeat.status_code == 200

    init_db_script.main(init_args)
    with open_connection(settings.database_path) as conn:
        devices = conn.execute("SELECT id, reader_mode, last_seen_at FROM devices").fetchall()
        assert len(devices) == 1
        assert (devices[0]["id"], devices[0]["reader_mode"]) == ("SIDE_GATE", "REAL")
        assert devices[0]["last_seen_at"] is not None
        assert conn.execute("SELECT COUNT(*) FROM books").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM members").fetchone()[0] == 0


# --- Yabancı anahtarlar -------------------------------------------------------


def test_copy_requires_existing_book(conn: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO book_copies (book_id, barcode) VALUES (?, ?)", (999, "BK9999"))


def test_loan_requires_existing_copy_and_member(conn: sqlite3.Connection) -> None:
    _insert_book_and_copy(conn)
    _insert_member(conn)

    with pytest.raises(sqlite3.IntegrityError):
        _insert_loan(conn, copy_id=999, member_id=1, returned_at=None)
    with pytest.raises(sqlite3.IntegrityError):
        _insert_loan(conn, copy_id=1, member_id=999, returned_at=None)


def test_gate_event_requires_existing_device(conn: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO gate_events (event_id, device_id, tags_json, results_json, decision, reason, "
            "observed_at, received_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            ("550e8400-e29b-41d4-a716-446655440000", "UNKNOWN", "[]", "[]", "ERROR",
             "API_UNAVAILABLE", NOW, NOW),
        )


# --- Tek aktif ödünç ----------------------------------------------------------


def test_second_active_loan_for_same_copy_is_rejected(conn: sqlite3.Connection) -> None:
    _insert_book_and_copy(conn)
    _insert_member(conn, 1)
    _insert_member(conn, 2)
    _insert_loan(conn, copy_id=1, member_id=1, returned_at=None)

    with pytest.raises(sqlite3.IntegrityError):
        _insert_loan(conn, copy_id=1, member_id=2, returned_at=None)


def test_returned_loans_do_not_block_new_active_loan(conn: sqlite3.Connection) -> None:
    _insert_book_and_copy(conn)
    _insert_member(conn)
    _insert_loan(conn, copy_id=1, member_id=1, returned_at=NOW)
    _insert_loan(conn, copy_id=1, member_id=1, returned_at=NOW)

    _insert_loan(conn, copy_id=1, member_id=1, returned_at=None)

    active = conn.execute("SELECT COUNT(*) FROM loans WHERE returned_at IS NULL").fetchone()[0]
    assert active == 1


def test_different_copies_can_be_borrowed_at_same_time(conn: sqlite3.Connection) -> None:
    _insert_book_and_copy(conn, 1)
    _insert_book_and_copy(conn, 2)
    _insert_member(conn)

    _insert_loan(conn, copy_id=1, member_id=1, returned_at=None)
    _insert_loan(conn, copy_id=2, member_id=1, returned_at=None)


# --- Benzersizlik -------------------------------------------------------------


def test_barcode_is_unique(conn: sqlite3.Connection) -> None:
    _insert_book_and_copy(conn)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO book_copies (book_id, barcode) VALUES (?, ?)", (1, "BK0001"))


def test_rfid_epc_is_unique_but_multiple_nulls_allowed(conn: sqlite3.Connection) -> None:
    _insert_book_and_copy(conn, 1)
    _insert_book_and_copy(conn, 2)  # iki kopya da rfid_epc = NULL

    conn.execute("UPDATE book_copies SET rfid_epc = ? WHERE id = ?", ("E20000000000000000000001", 1))
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE book_copies SET rfid_epc = ? WHERE id = ?", ("E20000000000000000000001", 2))


def test_isbn_is_not_unique(conn: sqlite3.Connection) -> None:
    conn.execute("INSERT INTO books (title, author, isbn) VALUES (?, ?, ?)", ("A", "X", "9780000000001"))
    conn.execute("INSERT INTO books (title, author, isbn) VALUES (?, ?, ?)", ("A", "X", "9780000000001"))


def test_card_uid_is_unique(conn: sqlite3.Connection) -> None:
    _insert_member(conn, 1)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO members (full_name, card_uid, is_active) VALUES (?, ?, ?)",
            ("Other", "MEM0001", 1),
        )


# --- Zorunlu alanlar ve izin verilen değerler ---------------------------------


@pytest.mark.parametrize(
    ("sql", "params"),
    [
        ("INSERT INTO books (title, author) VALUES (?, ?)", (None, "Author")),
        ("INSERT INTO books (title, author) VALUES (?, ?)", ("Title", None)),
        ("INSERT INTO members (full_name, card_uid, is_active) VALUES (?, ?, ?)", (None, "MEM1", 1)),
        ("INSERT INTO members (full_name, card_uid, is_active) VALUES (?, ?, ?)", ("Name", None, 1)),
        ("INSERT INTO members (full_name, card_uid, is_active) VALUES (?, ?, ?)", ("Name", "MEM1", None)),
        ("INSERT INTO members (full_name, card_uid, is_active) VALUES (?, ?, ?)", ("Name", "MEM1", 2)),
    ],
    ids=["book-title", "book-author", "member-name", "member-card", "member-active-null", "member-active-2"],
)
def test_required_fields_and_boolean_values(conn: sqlite3.Connection, sql: str, params: tuple) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(sql, params)


def test_reader_mode_must_be_mock_or_real(conn: sqlite3.Connection) -> None:
    _insert_device(conn, "GATE_01", "MOCK")
    _insert_device(conn, "GATE_02", "REAL")

    with pytest.raises(sqlite3.IntegrityError):
        _insert_device(conn, "GATE_03", "OTHER")


def test_gate_event_decision_must_be_known(conn: sqlite3.Connection) -> None:
    _insert_device(conn)

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO gate_events (event_id, device_id, tags_json, results_json, decision, reason, "
            "observed_at, received_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            ("550e8400-e29b-41d4-a716-446655440000", "GATE_01", "[]", "[]", "MAYBE", None, NOW, NOW),
        )
