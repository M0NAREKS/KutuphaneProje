"""Cihaz, heartbeat ve dashboard şemaları."""

from typing import Literal

from pydantic import BaseModel

from backend.app.schemas.common import NonEmptyStr

ReaderMode = Literal["MOCK", "REAL"]


class HeartbeatRequest(BaseModel):
    device_id: NonEmptyStr
    reader_mode: ReaderMode


class HeartbeatResponse(BaseModel):
    ok: bool


class Device(BaseModel):
    id: str
    name: str
    last_seen_at: str | None
    reader_mode: ReaderMode
    is_online: bool


class Dashboard(BaseModel):
    total_copies: int
    active_loans: int
    active_members: int
    denied_events: int
    online_devices: int
    total_devices: int
