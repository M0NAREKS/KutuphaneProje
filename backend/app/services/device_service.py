"""Cihaz durumu ve dashboard iş kuralları.

Çevrimiçi durumu saklanmaz: son heartbeat sunucu saatine göre en fazla 30 saniye önceyse cihaz
çevrimiçidir; 30 saniyeden eskiyse veya hiç heartbeat yoksa (null) çevrim dışıdır.
"""

import sqlite3
from datetime import datetime, timedelta

from backend.app.config import DEVICE_ONLINE_TIMEOUT_SECONDS
from backend.app.database import transaction
from backend.app.repositories import devices as devices_repo
from backend.app.repositories import stats as stats_repo
from backend.app.schemas.devices import Dashboard, Device
from backend.app.time_utils import parse_iso, to_iso

ONLINE_TIMEOUT = timedelta(seconds=DEVICE_ONLINE_TIMEOUT_SECONDS)


def is_online(last_seen_at: str | None, now: datetime) -> bool:
    if last_seen_at is None:
        return False
    return now - parse_iso(last_seen_at) <= ONLINE_TIMEOUT


def record_heartbeat(conn: sqlite3.Connection, device_id: str, reader_mode: str, now: datetime) -> None:
    """last_seen_at her zaman sunucunun kendi UTC saatiyle güncellenir."""
    with transaction(conn):
        devices_repo.record_heartbeat(conn, device_id, to_iso(now), reader_mode)


def list_devices(conn: sqlite3.Connection, now: datetime) -> list[Device]:
    return [
        Device(**dict(row), is_online=is_online(row["last_seen_at"], now))
        for row in devices_repo.list_devices(conn)
    ]


def get_dashboard(conn: sqlite3.Connection, now: datetime) -> Dashboard:
    with transaction(conn, read_only=True):
        devices = list_devices(conn, now)
        return Dashboard(
            total_copies=stats_repo.count_copies(conn),
            active_loans=stats_repo.count_active_loans(conn),
            active_members=stats_repo.count_active_members(conn),
            denied_events=stats_repo.count_events_by_decision(conn, "DENY"),
            online_devices=sum(device.is_online for device in devices),
            total_devices=len(devices),
        )
