"""Veritabanı tablolarını ve index'lerini oluşturur, isteğe bağlı olarak kapı cihazını kaydeder.

Tekrar çalıştırılabilir: yalnız eksik tablo/index'leri oluşturur, mevcut veriyi silmez.

Kullanım (depo kökünden):
    python -m backend.scripts.init_db
    python -m backend.scripts.init_db --env-file yol/.env
    python -m backend.scripts.init_db --register-device
"""

import argparse
from collections.abc import Sequence
from pathlib import Path

from backend.app.config import DEFAULT_ENV_FILE, load_settings
from backend.app.database import open_connection, transaction
from backend.app.migrations import migrate_schema
from backend.app.repositories.devices import register_device

def init_db(database_path: Path, *, device_id: str | None = None) -> None:
    with open_connection(database_path) as conn, transaction(conn):
        migrate_schema(conn)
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
