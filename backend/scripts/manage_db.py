"""Merkezi SQLite veritabanını çevrimiçi yedekler veya yeni bir dosyaya geri yükler."""

import argparse
import os
import sqlite3
import time
from collections.abc import Sequence
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from backend.app.config import DEFAULT_ENV_FILE, ConfigError, load_settings
from backend.app.database import open_connection, transaction
from backend.app.migrations import (
    CURRENT_TABLES, LIBRARY_TABLES, SCHEMA_VERSION, SchemaError, migrate_schema, schema_tables, schema_version,
)

BACKUP_TIMEOUT_SECONDS = 30


def _verify_snapshot(conn: sqlite3.Connection) -> None:
    version = schema_version(conn)
    if not 0 <= version <= SCHEMA_VERSION:
        raise SchemaError(f"Unsupported database schema version: {version}")
    expected = CURRENT_TABLES if version >= 2 else LIBRARY_TABLES
    if not expected <= schema_tables(conn):
        raise SchemaError("Snapshot does not contain the expected library schema")
    if conn.execute("PRAGMA integrity_check(1)").fetchone()[0] != "ok":
        raise SchemaError("Snapshot failed SQLite integrity check")
    if conn.execute("PRAGMA foreign_key_check").fetchone() is not None:
        raise SchemaError("Snapshot failed foreign key integrity check")


def create_snapshot(source: Path, destination: Path, *, restore: bool = False) -> None:
    """Doğrulanmış kopyayı hedefe atomik şekilde, dosyanın üzerine yazmadan yerleştirir."""
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"Destination already exists: {destination}")
    source_uri = source.resolve(strict=True).as_uri() + "?mode=ro"
    destination.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + BACKUP_TIMEOUT_SECONDS

    def check_deadline(_status: int, _remaining: int, _total: int) -> None:
        if time.monotonic() > deadline:
            raise TimeoutError("Timed out copying the SQLite snapshot")

    with TemporaryDirectory(prefix=".library-snapshot-", dir=destination.parent) as temporary:
        staged = Path(temporary) / "snapshot.sqlite3"
        staged.touch(mode=0o600)
        with closing(sqlite3.connect(source_uri, uri=True, timeout=0.5)) as original:
            with open_connection(staged) as copy:
                original.backup(copy, pages=128, progress=check_deadline, sleep=0.05)
                copy.execute("PRAGMA trusted_schema = OFF")
                copy.execute("PRAGMA journal_mode = DELETE")
                _verify_snapshot(copy)
                if restore:
                    with transaction(copy):
                        migrate_schema(copy)
                        copy.execute("DELETE FROM staff_sessions")
                        copy.execute("DELETE FROM staff_login_window")
                        copy.execute("UPDATE devices SET last_seen_at = NULL")
                    _verify_snapshot(copy)
        # Başka bir işlem bu sırada hedefi oluşturmuşsa link işlemi onu korur.
        os.link(staged, destination)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    backup = commands.add_parser("backup", help="Create a checked online snapshot")
    backup.add_argument("destination", type=Path)
    backup.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    restore = commands.add_parser("restore", help="Restore to a new database file")
    restore.add_argument("source", type=Path)
    restore.add_argument("destination", type=Path)
    args = parser.parse_args(argv)
    try:
        source = load_settings(args.env_file).database_path if args.command == "backup" else args.source
        create_snapshot(source, args.destination, restore=args.command == "restore")
    except (OSError, sqlite3.Error, ConfigError, SchemaError) as exc:
        parser.exit(1, f"Database {args.command} failed: {exc}\n")
    print(f"Database {args.command} completed: {args.destination}")


if __name__ == "__main__":
    main()
