"""devices tablosu için SQL erişimi. is_online saklanmaz; last_seen_at'ten hesaplanır."""

import sqlite3

_DEVICE_SELECT = "SELECT id, name, last_seen_at, reader_mode FROM devices"


def get_device(conn: sqlite3.Connection, device_id: str) -> sqlite3.Row | None:
    return conn.execute(f"{_DEVICE_SELECT} WHERE id = ?", (device_id,)).fetchone()


def list_devices(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(f"{_DEVICE_SELECT} ORDER BY id").fetchall()


def register_device(conn: sqlite3.Connection, device_id: str) -> bool:
    return conn.execute(
        "INSERT INTO devices (id, name, last_seen_at, reader_mode) VALUES (?, ?, NULL, 'MOCK') "
        "ON CONFLICT (id) DO NOTHING",
        (device_id, "Ana giriş kapısı"),
    ).rowcount == 1


def record_heartbeat(conn: sqlite3.Connection, device_id: str, last_seen_at: str, reader_mode: str) -> None:
    conn.execute(
        "UPDATE devices SET last_seen_at = ?, reader_mode = ? "
        "WHERE id = ? AND (last_seen_at IS NULL OR last_seen_at <= ?)",
        (last_seen_at, reader_mode, device_id, last_seen_at),
    )
