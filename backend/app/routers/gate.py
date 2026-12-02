"""Kapı uçları.

- device_router: Pi'nin çağırdığı uçlar (X-Device-Key gerekir; LAN'dan erişilebilir).
- staff_router: görevli olay listesi (yalnız loopback).
"""

from typing import Annotated

from fastapi import APIRouter, Query, Response, status
from pydantic import AwareDatetime

from backend.app.dependencies import AppSettings, DbConnection, Now
from backend.app.schemas.gate import (
    EventDecision,
    GateEvent,
    GateEventCreate,
    SaveEventResponse,
    VerifyRequest,
    VerifyResponse,
)
from backend.app.security import authenticate_device
from backend.app.services import gate_service

device_router = APIRouter(prefix="/gate", tags=["gate"])
staff_router = APIRouter(prefix="/gate", tags=["gate"])


@device_router.post("/verify", response_model=VerifyResponse)
def verify(data: VerifyRequest, conn: DbConnection, settings: AppSettings) -> VerifyResponse:
    authenticate_device(conn, settings, data.device_id)
    return gate_service.verify(conn, data.request_id, data.rfid_tags)


@device_router.post(
    "/events",
    response_model=SaveEventResponse,
    status_code=status.HTTP_201_CREATED,
    responses={200: {"model": SaveEventResponse, "description": "Duplicate event (same event_id and body)"}},
)
def save_event(
    data: GateEventCreate, response: Response, conn: DbConnection, settings: AppSettings, now: Now
) -> SaveEventResponse:
    authenticate_device(conn, settings, data.device_id)
    duplicate = gate_service.save_event(conn, data, now)
    if duplicate:
        response.status_code = status.HTTP_200_OK
    return SaveEventResponse(saved=True, duplicate=duplicate)


@staff_router.get("/events", response_model=list[GateEvent])
def list_events(
    conn: DbConnection,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    decision: EventDecision | None = None,
    observed_from: Annotated[AwareDatetime | None, Query(alias="from")] = None,
    observed_to: Annotated[AwareDatetime | None, Query(alias="to")] = None,
) -> list[GateEvent]:
    return gate_service.list_events(
        conn,
        limit=limit,
        decision=decision,
        observed_from=observed_from,
        observed_to=observed_to,
    )
