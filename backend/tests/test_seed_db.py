"""Aşama 1: ortak örnek veriler (seed_db) testleri.

Beklenen değerler docs/test-scenarios.md bölüm 1 ile birebir aynıdır.
"""

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import pytest

from backend.app.config import Settings
from backend.app.database import open_connection
from backend.scripts import seed_db as seed_db_script
from backend.scripts.init_db import init_db
from backend.scripts.seed_db import SeedError, seed_db

SEED_TIME = datetime(2026, 12, 1, 15, 0, 0, tzinfo=UTC)
LATER = datetime(2026, 12, 5, 9, 30, 0, tzinfo=UTC)

EXPECTED_BOOKS = [
    (1, "Suç ve Ceza", "BK0001", "E20000000000000000000001"),
    (2, "1984", "BK0002", "E20000000000000000000002"),
    (3, "Sefiller", "BK0003", "E20000000000000000000003"),
    (4, "Simyacı", "BK0004", "E20000000000000000000004"),
]
EXPECTED_MEMBERS = [
    (1, "Test Öğrenci", "MEM0001", 1),
    (2, "Test Öğrenci 2", "MEM0002", 1),
    (3, "Pasif Üye", "MEM0003", 0),
]


def _counts(conn: sqlite3.Connection) -> dict[str, int]:
    tables = ["books", "book_copies", "members", "loans", "devices", "gate_events"]
    return {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in tables}


def _active_copy_ids(conn: sqlite3.Connection) -> list[int]:
    rows = conn.execute("SELECT copy_id FROM loans WHERE returned_at IS NULL ORDER BY copy_id").fetchall()
    return [row["copy_id"] for row in rows]


@pytest.fixture
def seeded_db(tmp_path: Path) -> Path:
    database_path = tmp_path / "library.db"
    init_db(database_path)
    seed_db(database_path, now=SEED_TIME)
    return database_path


# --- İçerik -------------------------------------------------------------------


def test_seed_creates_books_and_copies(seeded_db: Path) -> None:
    with open_connection(seeded_db) as conn:
        rows = conn.execute(
            "SELECT b.id AS book_id, b.title, b.isbn, c.id AS copy_id, c.barcode, c.rfid_epc "
            "FROM book_copies c JOIN books b ON b.id = c.book_id ORDER BY c.id"
        ).fetchall()

    assert [(r["copy_id"], r["title"], r["barcode"], r["rfid_epc"]) for r in rows] == EXPECTED_BOOKS
    assert all(r["book_id"] == r["copy_id"] for r in rows)
    assert all(r["isbn"] is None for r in rows)


def test_seed_creates_members(seeded_db: Path) -> None:
    with open_connection(seeded_db) as conn:
        rows = conn.execute("SELECT id, full_name, card_uid, is_active FROM members ORDER BY id").fetchall()

    assert [tuple(r) for r in rows] == EXPECTED_MEMBERS


def test_seed_creates_gate_device(seeded_db: Path) -> None:
    with open_connection(seeded_db) as conn:
        rows = conn.execute("SELECT id, name, last_seen_at, reader_mode FROM devices").fetchall()

    assert len(rows) == 1
    assert rows[0]["id"] == "GATE_01"
    assert rows[0]["name"]
    assert rows[0]["last_seen_at"] is None
    assert rows[0]["reader_mode"] == "MOCK"


def test_seed_only_bk0001_is_borrowed_by_member_1(seeded_db: Path) -> None:
    with open_connection(seeded_db) as conn:
        loans = conn.execute("SELECT * FROM loans").fetchall()

    assert len(loans) == 1
    loan = loans[0]
    assert loan["copy_id"] == 1
    assert loan["member_id"] == 1
    assert loan["borrowed_at"] == "2026-12-01T15:00:00Z"
    assert loan["due_at"] == "2026-12-15T15:00:00Z"  # 14 gün sonra
    assert loan["returned_at"] is None


def test_seed_creates_no_gate_events(seeded_db: Path) -> None:
    with open_connection(seeded_db) as conn:
        assert _counts(conn)["gate_events"] == 0


# --- Tekrar çalıştırılabilirlik -----------------------------------------------


def test_second_seed_creates_no_duplicates(seeded_db: Path) -> None:
    with open_connection(seeded_db) as conn:
        before = _counts(conn)
        loan_before = tuple(conn.execute("SELECT * FROM loans").fetchone())

    seed_db(seeded_db, now=LATER)

    with open_connection(seeded_db) as conn:
        assert _counts(conn) == before
        assert tuple(conn.execute("SELECT * FROM loans").fetchone()) == loan_before


def test_seed_reports_what_it_inserted(tmp_path: Path) -> None:
    database_path = tmp_path / "library.db"

    first = seed_db(database_path, now=SEED_TIME)
    second = seed_db(database_path, now=LATER)

    assert first.inserted == {"books": 4, "book_copies": 4, "members": 3, "devices": 1, "loans": 1}
    assert second.inserted == {"books": 0, "book_copies": 0, "members": 0, "devices": 0, "loans": 0}


def test_reseed_does_not_reborrow_returned_bk0001(seeded_db: Path) -> None:
    with open_connection(seeded_db) as conn:
        conn.execute("UPDATE loans SET returned_at = ? WHERE copy_id = 1", ("2026-12-02T10:00:00Z",))

    seed_db(seeded_db, now=LATER)

    with open_connection(seeded_db) as conn:
        assert _active_copy_ids(conn) == []
        assert _counts(conn)["loans"] == 1


def test_reseed_keeps_loans_made_after_seeding(seeded_db: Path) -> None:
    with open_connection(seeded_db) as conn:
        conn.execute(
            "INSERT INTO loans (copy_id, member_id, borrowed_at, due_at, returned_at) VALUES (?, ?, ?, ?, ?)",
            (2, 2, "2026-12-02T10:00:00Z", "2026-12-16T10:00:00Z", None),
        )

    seed_db(seeded_db, now=LATER)

    with open_connection(seeded_db) as conn:
        assert _active_copy_ids(conn) == [1, 2]


def test_reseed_does_not_overwrite_staff_changes(seeded_db: Path) -> None:
    with open_connection(seeded_db) as conn:
        conn.execute("UPDATE members SET is_active = 0 WHERE id = 1")
        conn.execute("UPDATE devices SET last_seen_at = ?, reader_mode = 'REAL'", ("2026-12-02T10:00:00Z",))

    seed_db(seeded_db, now=LATER)

    with open_connection(seeded_db) as conn:
        assert conn.execute("SELECT is_active FROM members WHERE id = 1").fetchone()[0] == 0
        device = conn.execute("SELECT last_seen_at, reader_mode FROM devices").fetchone()
        assert tuple(device) == ("2026-12-02T10:00:00Z", "REAL")


def test_seed_creates_schema_when_missing(tmp_path: Path) -> None:
    database_path = tmp_path / "fresh.db"

    seed_db(database_path, now=SEED_TIME)

    with open_connection(database_path) as conn:
        assert _counts(conn)["books"] == 4


def test_seed_conflict_rolls_back_everything(tmp_path: Path) -> None:
    database_path = tmp_path / "library.db"
    init_db(database_path)
    with open_connection(database_path) as conn:
        # Seed'in kullanmak istediği barkod başka bir kopyada (farklı id) zaten var.
        conn.execute("INSERT INTO books (id, title, author) VALUES (10, 'Other', 'Someone')")
        conn.execute("INSERT INTO book_copies (id, book_id, barcode) VALUES (10, 10, 'BK0003')")
        before = _counts(conn)

    with pytest.raises(SeedError):
        seed_db(database_path, now=SEED_TIME)

    with open_connection(database_path) as conn:
        assert _counts(conn) == before


def test_seed_cli_uses_env_file_and_is_repeatable(test_env_file: Path, test_settings: Settings) -> None:
    seed_db_script.main(["--env-file", str(test_env_file)])
    seed_db_script.main(["--env-file", str(test_env_file)])

    with open_connection(test_settings.database_path) as conn:
        counts = _counts(conn)
        loan = conn.execute("SELECT borrowed_at, due_at FROM loans").fetchone()

    assert counts == {"books": 4, "book_copies": 4, "members": 3, "loans": 1, "devices": 1, "gate_events": 0}
    borrowed = datetime.fromisoformat(loan["borrowed_at"])
    due = datetime.fromisoformat(loan["due_at"])
    assert (due - borrowed).days == 14


def test_seed_cli_uses_configured_device_id(test_env_file: Path, test_settings: Settings) -> None:
    settings_text = test_env_file.read_text(encoding="utf-8")
    test_env_file.write_text(settings_text.replace("GATE_01", "SIDE_GATE"), encoding="utf-8")

    seed_db_script.main(["--env-file", str(test_env_file)])

    with open_connection(test_settings.database_path) as conn:
        assert [row["id"] for row in conn.execute("SELECT id FROM devices")] == ["SIDE_GATE"]
