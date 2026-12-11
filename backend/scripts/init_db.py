"""Veritabanı tablolarını ve index'lerini oluşturur, isteğe bağlı olarak kapı cihazını kaydeder.

Tekrar çalıştırılabilir: yalnız eksik tablo/index'leri oluşturur, mevcut veriyi silmez.

Kullanım (depo kökünden):
    python -m backend.scripts.init_db
    python -m backend.scripts.init_db --env-file yol/.env
    python -m backend.scripts.init_db --register-device
"""

import argparse
import sqlite3
from collections.abc import Sequence
from pathlib import Path

from backend.app.config import DEFAULT_ENV_FILE, load_settings
from backend.app.database import open_connection, transaction
from backend.app.repositories.devices import register_device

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


def create_schema(conn: sqlite3.Connection) -> None:
    """Tüm tablo ve index'leri tek transaction içinde oluşturur (varsa dokunmaz)."""
    with transaction(conn):
        for statement in SCHEMA_STATEMENTS:
            conn.execute(statement)


def init_db(database_path: Path, *, device_id: str | None = None) -> None:
    with open_connection(database_path) as conn:
        create_schema(conn)
        if device_id is not None:
            register_device(conn, device_id)


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Create database tables and indexes.")
    parser.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE, help="Path to the .env file")
    parser.add_argument("--register-device", action="store_true", help="Register the configured DEVICE_ID")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> None:
    args = parse_args(argv)
    settings = load_settings(args.env_file)
    init_db(settings.database_path, device_id=settings.device_id if args.register_device else None)
    print(f"Database schema is ready: {settings.database_path}")
    if args.register_device:
        print(f"Gate device is registered: {settings.device_id}")


if __name__ == "__main__":
    main()
