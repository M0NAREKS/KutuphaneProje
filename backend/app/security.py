"""Erişim kontrolleri.

Görevli (staff) uçları yalnız ana bilgisayarın loopback bağlantısından kabul edilir.
İstemci adresi doğrudan TCP bağlantısından alınır; X-Forwarded-For gibi başlıklara
güvenilmez (sunucu LAN testinde --no-proxy-headers ile çalıştırılır).
"""

from fastapi import HTTPException, Request, status

LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1"})


def require_loopback(request: Request) -> None:
    host = request.client.host if request.client else None
    if host not in LOOPBACK_HOSTS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This endpoint is only available from the local machine",
        )
