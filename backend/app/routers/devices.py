"""Cihaz ve dashboard uçları.

- device_router: heartbeat (X-Device-Key gerekir; LAN'dan erişilebilir).
- staff_router: cihaz listesi ve dashboard (yalnız loopback).
"""

from fastapi import APIRouter

from backend.app.dependencies import AppSettings, DbConnection, Now
from backend.app.schemas.devices import Dashboard, Device, DeviceHealth, HeartbeatRequest, HeartbeatResponse
from backend.app.security import authenticate_device
from backend.app.services import device_service

device_router = APIRouter(tags=["devices"])
staff_router = APIRouter(tags=["devices"])


@device_router.post("/devices/heartbeat", response_model=HeartbeatResponse)
def heartbeat(data: HeartbeatRequest, conn: DbConnection, settings: AppSettings, now: Now) -> HeartbeatResponse:
    authenticate_device(conn, settings, data.device_id)
    device_service.record_heartbeat(conn, data.device_id, data.reader_mode, now, data.health)
    return HeartbeatResponse(ok=True)


@staff_router.get("/devices", response_model=list[Device])
def list_devices(conn: DbConnection, now: Now) -> list[Device]:
    return device_service.list_devices(conn, now)


@staff_router.get("/devices/health", response_model=list[DeviceHealth])
def list_device_health(conn: DbConnection, now: Now) -> list[DeviceHealth]:
    return device_service.list_device_health(conn, now)


@staff_router.get("/dashboard", response_model=Dashboard, tags=["dashboard"])
def get_dashboard(conn: DbConnection, now: Now) -> Dashboard:
    return device_service.get_dashboard(conn, now)
