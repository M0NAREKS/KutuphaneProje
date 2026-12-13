"""Cihaz durumu ve dashboard iş kuralları.

Çevrimiçi durumu saklanmaz: son heartbeat sunucu saatine göre en fazla 30 saniye önceyse cihaz
çevrimiçidir; 30 saniyeden eskiyse veya hiç heartbeat yoksa (null) çevrim dışıdır.
"""

import sqlite3
from datetime import datetime, timedelta

from pydantic import ValidationError

from backend.app.config import DEVICE_ONLINE_TIMEOUT_SECONDS
from backend.app.database import transaction
from backend.app.repositories import devices as devices_repo
from backend.app.repositories import stats as stats_repo
from backend.app.schemas.devices import Dashboard, Device, DeviceHealth, GateHealth
from backend.app.time_utils import parse_iso, to_iso

ONLINE_TIMEOUT = timedelta(seconds=DEVICE_ONLINE_TIMEOUT_SECONDS)


def is_online(last_seen_at: str | None, now: datetime) -> bool:
    if last_seen_at is None:
        return False
    return now - parse_iso(last_seen_at) <= ONLINE_TIMEOUT


def record_heartbeat(
    conn: sqlite3.Connection, device_id: str, reader_mode: str, now: datetime,
    health: GateHealth | None = None,
) -> None:
    """last_seen_at her zaman sunucunun kendi UTC saatiyle güncellenir."""
    with transaction(conn):
        if devices_repo.record_heartbeat(conn, device_id, to_iso(now), reader_mode):
            devices_repo.record_health(conn, device_id, health.model_dump_json() if health is not None else None)


def list_device_health(conn: sqlite3.Connection, now: datetime) -> list[DeviceHealth]:
    result = []
    for row in devices_repo.list_device_health(conn):
        if not is_online(row["last_seen_at"], now):
            result.append(DeviceHealth(id=row["id"], state="disconnected"))
        elif row["health_json"] is None:
            result.append(DeviceHealth(id=row["id"], state="unknown"))
        else:
            try:
                health = GateHealth.model_validate_json(row["health_json"])
            except ValidationError:
                result.append(DeviceHealth(id=row["id"], state="unavailable"))
                continue
            states = {health.reader, health.gpio, health.backend, health.heartbeat, health.queue}
            state = "unavailable" if "unavailable" in states else "healthy" if states == {"healthy"} else "degraded"
            result.append(DeviceHealth(id=row["id"], state=state, health=health))
    return result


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
