"""Merkezi SQLite veritabanı için sıralı şema geçişleri."""

import sqlite3
from contextlib import closing
from pathlib import Path

from backend.app.database import transaction
from backend.app.staff_auth import AUTH_SCHEMA_STATEMENTS

SCHEMA_VERSION = 3
LIBRARY_TABLES = frozenset({"books", "book_copies", "members", "loans", "devices", "gate_events"})
AUTH_TABLES = frozenset({"staff_users", "staff_sessions", "staff_login_window"})
CURRENT_TABLES = LIBRARY_TABLES | AUTH_TABLES | {"device_health"}
DEVICE_HEALTH_STATEMENTS = (
    """
    CREATE TABLE device_health (
        device_id TEXT PRIMARY KEY REFERENCES devices(id) ON DELETE CASCADE,
        health_json TEXT NOT NULL
    )
    """,
)

SCHEMA_STATEMENTS = (
    """
    CREATE TABLE IF NOT EXISTS books (
        id      INTEGER PRIMARY KEY,
        title   TEXT NOT NULL,
        author  TEXT NOT NULL,
        isbn    TEXT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS book_copies (
        id        INTEGER PRIMARY KEY,
        book_id   INTEGER NOT NULL REFERENCES books (id),
        barcode   TEXT NOT NULL UNIQUE,
        rfid_epc  TEXT NULL UNIQUE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS members (
        id         INTEGER PRIMARY KEY,
        full_name  TEXT NOT NULL,
        card_uid   TEXT NOT NULL UNIQUE,
        is_active  BOOLEAN NOT NULL CHECK (is_active IN (0, 1))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS loans (
        id           INTEGER PRIMARY KEY,
        copy_id      INTEGER NOT NULL REFERENCES book_copies (id),
        member_id    INTEGER NOT NULL REFERENCES members (id),
        borrowed_at  TEXT NOT NULL,
        due_at       TEXT NOT NULL,
        returned_at  TEXT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS devices (
        id            TEXT PRIMARY KEY,
        name          TEXT NOT NULL,
        last_seen_at  TEXT NULL,
        reader_mode   TEXT NOT NULL CHECK (reader_mode IN ('MOCK', 'REAL'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS gate_events (
        event_id      TEXT PRIMARY KEY,
        device_id     TEXT NOT NULL REFERENCES devices (id),
        tags_json     TEXT NOT NULL,
        results_json  TEXT NOT NULL,
        decision      TEXT NOT NULL CHECK (decision IN ('ALLOW', 'DENY', 'REVIEW', 'ERROR')),
        reason        TEXT NULL,
        observed_at   TEXT NOT NULL,
        received_at   TEXT NOT NULL
    )
    """,
    # Tek aktif ödünç kuralı: bir kopyanın returned_at'i boş en fazla bir kaydı olabilir.
    """
    CREATE UNIQUE INDEX IF NOT EXISTS one_active_loan
    ON loans (copy_id) WHERE returned_at IS NULL
    """,
    # Yabancı anahtar ve sık filtrelenen sütunlar için index'ler.
    "CREATE INDEX IF NOT EXISTS idx_book_copies_book_id ON book_copies (book_id)",
    "CREATE INDEX IF NOT EXISTS idx_loans_copy_id ON loans (copy_id)",
    "CREATE INDEX IF NOT EXISTS idx_loans_member_id ON loans (member_id)",
    "CREATE INDEX IF NOT EXISTS idx_gate_events_device_id ON gate_events (device_id)",
    "CREATE INDEX IF NOT EXISTS idx_gate_events_observed_at ON gate_events (observed_at)",
    "CREATE INDEX IF NOT EXISTS idx_gate_events_decision ON gate_events (decision)",
)


class SchemaError(Exception):
    """Desteklenmeyen veya kullanılmaya hazır olmayan şema."""


def schema_version(conn: sqlite3.Connection) -> int:
    return conn.execute("PRAGMA user_version").fetchone()[0]


def schema_tables(conn: sqlite3.Connection) -> set[str]:
    return {row[0] for row in conn.execute("SELECT name FROM sqlite_schema WHERE type = 'table'")}


def create_schema(conn: sqlite3.Connection) -> None:
    """Boş ve önceki sürümlerdeki veritabanlarına atomik ve sıralı geçiş uygular."""
    with transaction(conn):
        migrate_schema(conn)


def migrate_schema(conn: sqlite3.Connection) -> None:
    version = schema_version(conn)
    if not 0 <= version <= SCHEMA_VERSION:
        raise SchemaError(f"Unsupported database schema version: {version}")
    migrations = (SCHEMA_STATEMENTS, AUTH_SCHEMA_STATEMENTS, DEVICE_HEALTH_STATEMENTS)
    for next_version, statements in enumerate(migrations[version:], start=version + 1):
        for statement in statements:
            conn.execute(statement)
        # Sürüm numarası, yalnız iç geçiş dizisinin indeksinden üretilir.
        conn.execute(f"PRAGMA user_version = {next_version}")


def require_current_schema(path: Path) -> None:
    """Sunucu eski veya eksik şema ile bağlantı kabul etmeye başlamaz."""
    try:
        uri = path.resolve(strict=True).as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as conn:
            version = schema_version(conn)
            tables = schema_tables(conn)
    except (OSError, sqlite3.Error):
        raise SchemaError("Database unavailable. Run backend.scripts.init_db before starting.") from None
    if version != SCHEMA_VERSION:
        raise SchemaError(
            f"Database schema version {version}, expected {SCHEMA_VERSION}. "
            "Run backend.scripts.init_db before starting."
        )
    if not CURRENT_TABLES <= tables:
        raise SchemaError("Database schema is incomplete. Verify the database or restore a checked backup.")
