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


def record_heartbeat(conn: sqlite3.Connection, device_id: str, last_seen_at: str, reader_mode: str) -> bool:
    result = conn.execute(
        "UPDATE devices SET last_seen_at = ?, reader_mode = ? "
        "WHERE id = ? AND (last_seen_at IS NULL OR last_seen_at <= ?)",
        (last_seen_at, reader_mode, device_id, last_seen_at),
    )
    return result.rowcount == 1


def record_health(conn: sqlite3.Connection, device_id: str, health_json: str | None) -> None:
    if health_json is None:
        conn.execute("DELETE FROM device_health WHERE device_id = ?", (device_id,))
    else:
        conn.execute(
            """
            INSERT INTO device_health(device_id, health_json) VALUES (?, ?)
            ON CONFLICT(device_id) DO UPDATE SET health_json = excluded.health_json
            """,
            (device_id, health_json),
        )


def list_device_health(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        """
        SELECT devices.id, devices.last_seen_at, device_health.health_json
        FROM devices LEFT JOIN device_health ON device_health.device_id = devices.id
        ORDER BY devices.id
        """
    ).fetchall()
