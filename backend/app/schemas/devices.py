"""Cihaz, heartbeat ve dashboard şemaları."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from backend.app.schemas.common import NonEmptyStr

ReaderMode = Literal["MOCK", "REAL"]
HealthState = Literal["unknown", "healthy", "degraded", "disconnected", "unavailable"]


class GateHealth(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reader: HealthState
    gpio: HealthState
    backend: HealthState
    heartbeat: HealthState
    queue: HealthState
    output_mode: Literal["mock", "gpio"]
    pending: int | None = Field(ge=0, le=2**31 - 1, strict=True)
    failed: int | None = Field(ge=0, le=2**31 - 1, strict=True)


class HeartbeatRequest(BaseModel):
    device_id: NonEmptyStr
    reader_mode: ReaderMode
    health: GateHealth | None = None


class HeartbeatResponse(BaseModel):
    ok: bool


class Device(BaseModel):
    id: str
    name: str
    last_seen_at: str | None
    reader_mode: ReaderMode
    is_online: bool


class DeviceHealth(BaseModel):
    id: str
    state: HealthState
    health: GateHealth | None = None


class Dashboard(BaseModel):
    total_copies: int
    active_loans: int
    active_members: int
    denied_events: int
    online_devices: int
    total_devices: int
