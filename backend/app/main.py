"""FastAPI uygulamasının giriş noktası.

Çalıştırma (depo kökünden):
    python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
"""

import logging
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.routing import Match, Mount, get_route_path
from starlette.types import Scope

from backend.app.config import DEFAULT_FRONTEND_DIR
from backend.app.errors import register_exception_handlers
from backend.app.routers import books, devices, gate, health, loans, members
from backend.app.security import require_device_key, require_loopback

API_PREFIX = "/api/v1"

logger = logging.getLogger("backend")


class _FrontendMount(Mount):
    def matches(self, scope: Scope) -> tuple[Match, Scope]:
        path = get_route_path(scope)
        # Bir statik dosya veya kök mount, API'nin 404 ve 405 yanıtlarını gölgelememeli.
        if path == "/api" or path.startswith("/api/"):
            return Match.NONE, {}
        return super().matches(scope)


def _mount_frontend(app: FastAPI, frontend_dir: Path | None) -> None:
    """Frontend klasörünü kök adrese bağlar. Klasör yoksa uygulama yine çalışır (yalnız API)."""
    if frontend_dir is None:
        return
    if not frontend_dir.is_dir():
        logger.warning("Frontend directory not found, serving API only: %s", frontend_dir)
        return
    # html=True: "/" isteğinde index.html sunulur.
    app.router.routes.append(_FrontendMount("/", app=StaticFiles(directory=frontend_dir, html=True), name="frontend"))


def create_app(frontend_dir: Path | None = DEFAULT_FRONTEND_DIR) -> FastAPI:
    app = FastAPI(
        title="Smart Library System API",
        version="0.1.0",
        description="Akıllı Kütüphane Sistemi merkezi sunucusu (FastAPI + SQLite).",
    )
    register_exception_handlers(app)

    # Açık uç: Pi bağlantı kontrolü için LAN'dan da erişilebilir.
    app.include_router(health.router, prefix=API_PREFIX)

    # Görevli uçları: yalnız loopback (127.0.0.1 / ::1). Kontrol, gövde doğrulamasından önce çalışır.
    staff_only = [Depends(require_loopback)]
    app.include_router(books.books_router, prefix=API_PREFIX, dependencies=staff_only)
    app.include_router(books.copies_router, prefix=API_PREFIX, dependencies=staff_only)
    app.include_router(members.router, prefix=API_PREFIX, dependencies=staff_only)
    app.include_router(loans.router, prefix=API_PREFIX, dependencies=staff_only)
    app.include_router(devices.staff_router, prefix=API_PREFIX, dependencies=staff_only)
    app.include_router(gate.staff_router, prefix=API_PREFIX, dependencies=staff_only)

    # Cihaz (Pi) uçları: her adresten, ancak geçerli X-Device-Key ile. Anahtar kontrolü gövde
    # doğrulamasından önce, device_id kontrolü uç içinde yapılır.
    device_only = [Depends(require_device_key)]
    app.include_router(gate.device_router, prefix=API_PREFIX, dependencies=device_only)
    app.include_router(devices.device_router, prefix=API_PREFIX, dependencies=device_only)

    # Frontend en SONA bağlanır: önce API yolları eşleşir, /api/v1 ve /docs gölgelenmez.
    _mount_frontend(app, frontend_dir)
    return app


app = create_app()
