"""Sunucu sağlık kontrolü.

Ekip kararı: /health hem loopback'ten hem yerel ağdan (Pi) erişilebilir; cihaz anahtarı gerekmez.
"""

from fastapi import APIRouter

from backend.app.schemas.health import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def get_health() -> HealthResponse:
    return HealthResponse(status="ok")
