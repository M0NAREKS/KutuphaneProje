"""SQLite yedekleme ve geçişte veri bütünlüğü."""

import sqlite3

import pytest

from backend.app.database import open_connection, transaction
from backend.app.migrations import SCHEMA_STATEMENTS, SCHEMA_VERSION, SchemaError, require_current_schema, schema_version
from backend.app.staff_auth import provision_staff, start_staff_session
from backend.scripts.init_db import init_db
from backend.scripts.manage_db import create_snapshot, main


def test_upgrade_legacy_database_preserves_catalog_and_is_repeatable(tmp_path):
    db = tmp_path / "legacy.db"
    with open_connection(db) as conn, transaction(conn):
        for statement in SCHEMA_STATEMENTS:
            conn.execute(statement)
        conn.execute("INSERT INTO books (id, title, author) VALUES (?, ?, ?)", (73, "Legacy", "Author"))
        conn.execute("INSERT INTO book_copies (book_id, barcode) VALUES (?, ?)", (73, "Old code"))
    init_db(db, device_id="GATE_01")
    init_db(db, device_id="GATE_01")
    with open_connection(db) as conn:
        assert schema_version(conn) == SCHEMA_VERSION
        assert conn.execute("SELECT title FROM books WHERE id = 73").fetchone()[0] == "Legacy"
        assert conn.execute("SELECT barcode FROM book_copies").fetchone()[0] == "Old code"
        assert conn.execute("SELECT COUNT(*) FROM devices").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM staff_users").fetchone()[0] == 0


def test_migration_rejects_future_version_without_writes(tmp_path):
    path = tmp_path / "future.db"
    with open_connection(path) as conn:
        conn.execute("PRAGMA user_version = 500")
    with pytest.raises(SchemaError, match="500"):
        init_db(path, device_id="GATE_01")
    with open_connection(path) as conn:
        assert schema_version(conn) == 500
        assert conn.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()[0] == 0


def test_startup_preflight_refuses_uninitialized_files(tmp_path):
    path = tmp_path / "library.db"
    with pytest.raises(SchemaError, match="Run backend.scripts.init_db"):
        require_current_schema(path)
    assert not path.exists()
    with open_connection(path):
        pass
    with pytest.raises(SchemaError, match="version 0"):
        require_current_schema(path)
    init_db(path)
    require_current_schema(path)


def test_backup_excludes_uncommitted_writes_and_restore_resets_live_state(seeded_settings, tmp_path):
    source = seeded_settings.database_path
    backup, restored = (tmp_path / name for name in ("backup.db", "restored.db"))
    password = "example local staff credential"
    provision_staff(source, "keeper", password)
    with open_connection(source) as conn:
        assert start_staff_session(conn, "keeper", password, None, 1234) is not None
        conn.execute("UPDATE devices SET last_seen_at = '2026-12-11T12:00:00Z'")
        with transaction(conn):
            conn.execute("INSERT INTO books (title, author) VALUES ('Pending', 'Author')")
            create_snapshot(source, backup)
        conn.execute("UPDATE books SET title = 'After backup' WHERE id = 1")
    create_snapshot(backup, restored, restore=True)
    with open_connection(restored) as conn:
        assert schema_version(conn) == SCHEMA_VERSION
        assert conn.execute("SELECT COUNT(*) FROM books").fetchone()[0] == 4
        assert conn.execute("SELECT title FROM books WHERE id = 1").fetchone()[0] == "Suç ve Ceza"
        assert conn.execute("SELECT COUNT(*) FROM loans WHERE returned_at IS NULL").fetchone()[0] == 1
        assert conn.execute("SELECT last_seen_at FROM devices").fetchone()[0] is None
        assert conn.execute("SELECT COUNT(*) FROM staff_sessions").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM staff_users").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM staff_login_window").fetchone()[0] == 0
    with open_connection(backup) as conn:
        assert conn.execute("SELECT last_seen_at FROM devices").fetchone()[0] == "2026-12-11T12:00:00Z"
        assert conn.execute("SELECT COUNT(*) FROM staff_sessions").fetchone()[0] == 1


def test_restore_refuses_overwrite_and_corrupt_backups(seeded_settings, tmp_path):
    source = seeded_settings.database_path
    before = source.read_bytes()
    with pytest.raises(FileExistsError):
        create_snapshot(source, source, restore=True)
    assert source.read_bytes() == before
    corrupt = tmp_path / "corrupt.db"
    corrupt.write_bytes(b"broken")
    destination = tmp_path / "restore.db"
    with pytest.raises(sqlite3.DatabaseError):
        create_snapshot(corrupt, destination, restore=True)
    assert not destination.exists()


def test_restore_rejects_non_library_database(tmp_path):
    source = tmp_path / "other.db"
    destination = tmp_path / "restored.db"
    with open_connection(source) as conn:
        conn.execute("CREATE TABLE other (id INTEGER)")
    with pytest.raises(SchemaError, match="library schema"):
        create_snapshot(source, destination, restore=True)
    assert not destination.exists()


def test_backup_command_and_restore_command(test_env_file, test_settings, tmp_path):
    init_db(test_settings.database_path)
    backup = tmp_path / "backup.db"
    restored = tmp_path / "restored.db"
    main(["backup", str(backup), "--env-file", str(test_env_file)])
    main(["restore", str(backup), str(restored), "--yes"])
    assert backup.is_file() and restored.is_file()


def test_backup_verify_leaves_snapshot_unchanged(seeded_settings, tmp_path):
    snapshot = tmp_path / "snapshot.db"
    create_snapshot(seeded_settings.database_path, snapshot)
    original = snapshot.read_bytes()
    main(["verify", str(snapshot)])
    assert snapshot.read_bytes() == original


def test_restore_requires_confirmation(seeded_settings, tmp_path, monkeypatch):
    target = tmp_path / "restored.db"
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    with pytest.raises(SystemExit, match="2"):
        main(["restore", str(seeded_settings.database_path), str(target)])
    assert not target.exists()


def test_interactive_restore_accepts_only_explicit_confirmation(seeded_settings, tmp_path, monkeypatch):
    target = tmp_path / "restored.db"
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda _: "no")
    with pytest.raises(SystemExit, match="1"):
        main(["restore", str(seeded_settings.database_path), str(target)])
    assert not target.exists()
    monkeypatch.setattr("builtins.input", lambda _: "RESTORE")
    main(["restore", str(seeded_settings.database_path), str(target)])
    main(["verify", str(target)])


def test_v2_backup_restores_and_migrates_without_touching_source(seeded_settings, tmp_path):
    source = seeded_settings.database_path
    with open_connection(source) as conn:
        conn.execute("DROP TABLE device_health")
        conn.execute("PRAGMA user_version = 2")
        conn.execute("UPDATE books SET title = 'Kept during migration' WHERE id = 1")
    snapshot = tmp_path / "v2-backup.db"
    restored = tmp_path / "new-library.db"
    create_snapshot(source, snapshot)
    main(["verify", str(snapshot)])
    create_snapshot(snapshot, restored, restore=True)
    with open_connection(source) as conn:
        assert schema_version(conn) == 2
    with open_connection(restored) as conn:
        assert schema_version(conn) == SCHEMA_VERSION
        assert conn.execute("SELECT title FROM books WHERE id = 1").fetchone()[0] == "Kept during migration"
        assert conn.execute("SELECT COUNT(*) FROM loans WHERE returned_at IS NULL").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM device_health").fetchone()[0] == 0
