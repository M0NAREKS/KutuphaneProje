"""Erişim kontrolleri.

Görevli (staff) uçları yalnız ana bilgisayarın loopback bağlantısından kabul edilir.
İstemci adresi doğrudan TCP bağlantısından alınır; X-Forwarded-For gibi başlıklara
güvenilmez (sunucu LAN testinde --no-proxy-headers ile çalıştırılır).

Cihaz (Pi) uçları iki adımda doğrulanır; herhangi biri başarısızsa 401:
1. require_device_key: X-Device-Key başlığı .env'deki anahtarla aynı mı? (gövde doğrulamasından önce)
2. authenticate_device: gövdedeki device_id anahtarın cihazı mı ve devices tablosunda kayıtlı mı?
401 mesajı hangi adımın başarısız olduğunu açığa vurmaz.
"""

import secrets
import sqlite3
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import Depends, Header, HTTPException, Request, status

from backend.app.config import Settings, get_settings
from backend.app.repositories import devices as devices_repo

LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1"})
STAFF_HOSTS = LOOPBACK_HOSTS | {"localhost"}
DEVICE_AUTH_ERROR = "Invalid device credentials"
PROXY_HEADERS = {"forwarded", "x-forwarded-proto", "x-forwarded-for"}


def require_loopback(request: Request) -> None:
    host = request.client.host if request.client else None
    if host not in LOOPBACK_HOSTS or any(name in request.headers for name in PROXY_HEADERS):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This endpoint is only available from the local machine",
        )


def require_staff_host(request: Request) -> None:
    # Tarayıcıdaki yönetim arayüzü yalnız yerel Host adlarına cevap verir.
    hosts = request.headers.getlist("host")
    try:
        host = urlsplit(f"//{hosts[0]}") if len(hosts) == 1 else None
        if (host is not None and host.hostname in STAFF_HOSTS and host.username is None
                and not (host.path or host.query or host.fragment)):
            _ = host.port
            return
    except ValueError:
        pass
    raise HTTPException(status.HTTP_403_FORBIDDEN, "Invalid staff host")


def require_staff_boundary(request: Request) -> None:
    require_loopback(request)
    require_staff_host(request)
    origins = request.headers.getlist("origin")
    if (origins and origins != [f"{request.url.scheme}://{request.url.netloc}"]
            or request.headers.get("sec-fetch-site") == "cross-site"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Cross-origin staff request")


def require_secure_transport(request: Request) -> None:
    if request.url.scheme != "https" or any(name in request.headers for name in PROXY_HEADERS):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Direct HTTPS connection is required")


def _same_secret(given: str, expected: str) -> bool:
    # Sabit süreli karşılaştırma: zamanlama farkından anahtar tahmin edilemez.
    return secrets.compare_digest(given.encode("utf-8"), expected.encode("utf-8"))


def _unauthorized() -> HTTPException:
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=DEVICE_AUTH_ERROR)


def require_device_key(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    x_device_key: Annotated[str | None, Header()] = None,
) -> None:
    if settings.staff_auth_mode == "secure":
        require_secure_transport(request)
    else:
        require_loopback(request)
    if (x_device_key is None or len(request.headers.getlist("x-device-key")) != 1
            or not _same_secret(x_device_key, settings.device_api_key)):
        raise _unauthorized()


def authenticate_device(conn: sqlite3.Connection, settings: Settings, device_id: str) -> None:
    if not _same_secret(device_id, settings.device_id):
        raise _unauthorized()
    if devices_repo.get_device(conn, device_id) is None:
        raise _unauthorized()
