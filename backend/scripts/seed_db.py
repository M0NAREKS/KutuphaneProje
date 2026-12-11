"""Ortak örnek verileri (docs/test-scenarios.md bölüm 1) ve GATE_01 cihazını ekler.

Tekrar çalıştırılabilir:
- Kayıtlar sabit ID'lerle eklenir; ID'si zaten var olan kayda dokunulmaz (görevlinin
  yaptığı değişiklikler ezilmez, mükerrer kayıt oluşmaz).
- BK0001'in başlangıç ödüncü yalnız kopya bu çalıştırmada ilk kez oluşturulduysa eklenir.
  Böylece iade edilmiş BK0001 seed tekrar çalışınca yeniden ödünçte görünmez.
- Tüm işlem tek transaction'dır; bir çakışma olursa hiçbir şey eklenmez.

Kullanım (depo kökünden):
    python -m backend.scripts.seed_db
    python -m backend.scripts.seed_db --env-file yol/.env
"""

import argparse
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from backend.app.config import DEFAULT_ENV_FILE, LOAN_PERIOD_DAYS, load_settings
from backend.app.database import open_connection, transaction
from backend.app.time_utils import to_iso, utc_now
from backend.scripts.init_db import create_schema

# (id, title, author, barcode, rfid_epc) — kitap ve kopya ID'leri aynıdır.
SEED_BOOKS = (
    (1, "Suç ve Ceza", "Fyodor Dostoyevski", "BK0001", "E20000000000000000000001"),
    (2, "1984", "George Orwell", "BK0002", "E20000000000000000000002"),
    (3, "Sefiller", "Victor Hugo", "BK0003", "E20000000000000000000003"),
    (4, "Simyacı", "Paulo Coelho", "BK0004", "E20000000000000000000004"),
)

# (id, full_name, card_uid, is_active)
SEED_MEMBERS = (
    (1, "Test Öğrenci", "MEM0001", True),
    (2, "Test Öğrenci 2", "MEM0002", True),
    (3, "Pasif Üye", "MEM0003", False),
)

# (id, name, reader_mode)
SEED_DEVICES = (("GATE_01", "Ana giriş kapısı", "MOCK"),)

# (copy_id, member_id) — başlangıçta yalnız BK0001, üye 1'de ödünçte.
SEED_LOANS = ((1, 1),)


class SeedError(Exception):
    """Örnek veriler mevcut veriyle çakıştığında fırlatılır."""


@dataclass
class SeedReport:
    inserted: dict[str, int] = field(
        default_factory=lambda: {"books": 0, "book_copies": 0, "members": 0, "devices": 0, "loans": 0}
    )


def _insert_if_missing(conn: sqlite3.Connection, sql: str, params: tuple) -> bool:
    """Kaydı ekler; aynı ID zaten varsa dokunmaz. Eklendiyse True döner."""
    return conn.execute(sql, params).rowcount == 1


def _seed(conn: sqlite3.Connection, now: datetime) -> SeedReport:
    report = SeedReport()
    created_copy_ids: set[int] = set()

    for book_id, title, author, barcode, rfid_epc in SEED_BOOKS:
        if _insert_if_missing(
            conn,
            "INSERT INTO books (id, title, author, isbn) VALUES (?, ?, ?, NULL) ON CONFLICT (id) DO NOTHING",
            (book_id, title, author),
        ):
            report.inserted["books"] += 1
        if _insert_if_missing(
            conn,
            "INSERT INTO book_copies (id, book_id, barcode, rfid_epc) VALUES (?, ?, ?, ?) "
            "ON CONFLICT (id) DO NOTHING",
            (book_id, book_id, barcode, rfid_epc),
        ):
            report.inserted["book_copies"] += 1
            created_copy_ids.add(book_id)

    for member_id, full_name, card_uid, is_active in SEED_MEMBERS:
        if _insert_if_missing(
            conn,
            "INSERT INTO members (id, full_name, card_uid, is_active) VALUES (?, ?, ?, ?) "
            "ON CONFLICT (id) DO NOTHING",
            (member_id, full_name, card_uid, int(is_active)),
        ):
            report.inserted["members"] += 1

    for device_id, name, reader_mode in SEED_DEVICES:
        if _insert_if_missing(
            conn,
            "INSERT INTO devices (id, name, last_seen_at, reader_mode) VALUES (?, ?, NULL, ?) "
            "ON CONFLICT (id) DO NOTHING",
            (device_id, name, reader_mode),
        ):
            report.inserted["devices"] += 1

    borrowed_at = to_iso(now)
    due_at = to_iso(now + timedelta(days=LOAN_PERIOD_DAYS))
    for copy_id, member_id in SEED_LOANS:
        if copy_id not in created_copy_ids:
            continue
        conn.execute(
            "INSERT INTO loans (copy_id, member_id, borrowed_at, due_at, returned_at) VALUES (?, ?, ?, ?, NULL)",
            (copy_id, member_id, borrowed_at, due_at),
        )
        report.inserted["loans"] += 1

    return report


def seed_db(database_path: Path, now: datetime | None = None) -> SeedReport:
    """Örnek verileri ekler. Şema yoksa önce oluşturur."""
    seed_time = now or utc_now()
    with open_connection(database_path) as conn:
        create_schema(conn)
        try:
            with transaction(conn):
                return _seed(conn, seed_time)
        except sqlite3.IntegrityError as error:
            raise SeedError(
                f"Seed data conflicts with existing data, nothing was inserted: {error}"
            ) from error


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Insert shared sample data and the GATE_01 device.")
    parser.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE, help="Path to the .env file")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> None:
    args = parse_args(argv)
    settings = load_settings(args.env_file)
    report = seed_db(settings.database_path)
    summary = ", ".join(f"{table}={count}" for table, count in report.inserted.items())
    print(f"Seed finished ({settings.database_path}). Inserted: {summary}")


if __name__ == "__main__":
    main()
