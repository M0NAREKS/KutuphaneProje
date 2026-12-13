"""FastAPI uygulamasının giriş noktası.

Çalıştırma (depo kökünden):
    python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
"""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html
from fastapi.staticfiles import StaticFiles
from starlette.responses import Response
from starlette.routing import Match, Mount, get_route_path
from starlette.types import Scope

from backend.app.config import DEFAULT_FRONTEND_DIR, get_settings
from backend.app.dependencies import AppSettings
from backend.app.errors import register_exception_handlers
from backend.app.migrations import require_current_schema
from backend.app.routers import auth, books, devices, gate, health, loans, members
from backend.app.security import (
    require_device_key,
    require_loopback,
    require_secure_transport,
    require_staff_boundary,
    require_staff_host,
)

API_PREFIX = "/api/v1"

logger = logging.getLogger("backend")


class _FrontendMount(Mount):
    def matches(self, scope: Scope) -> tuple[Match, Scope]:
        path = get_route_path(scope)
        # Bir statik dosya veya kök mount, API'nin 404 ve 405 yanıtlarını gölgelememeli.
        if path == "/api" or path.startswith("/api/"):
            return Match.NONE, {}
        return super().matches(scope)


class _StaffStaticFiles(StaticFiles):
    async def get_response(self, path: str, scope: Scope) -> Response:
        request = Request(scope)
        require_loopback(request)
        require_staff_host(request)
        response = await super().get_response(path, scope)
        response.headers["Content-Security-Policy"] = "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response


def _mount_frontend(app: FastAPI, frontend_dir: Path | None) -> None:
    """Frontend klasörünü kök adrese bağlar. Klasör yoksa uygulama yine çalışır (yalnız API)."""
    if frontend_dir is None:
        return
    if not frontend_dir.is_dir():
        logger.warning("Frontend directory not found, serving API only: %s", frontend_dir)
        return
    # html=True: "/" isteğinde index.html sunulur.
    app.router.routes.append(_FrontendMount(
        "/", app=_StaffStaticFiles(directory=frontend_dir, html=True), name="frontend"
    ))


@asynccontextmanager
async def _configured_lifespan(app: FastAPI):
    settings_loader = app.dependency_overrides.get(get_settings, get_settings)
    require_current_schema(settings_loader().database_path)
    yield


def create_app(frontend_dir: Path | None = DEFAULT_FRONTEND_DIR, *, validate_settings: bool = False) -> FastAPI:
    app = FastAPI(
        title="Smart Library System API",
        version="0.4.1",
        description="Akıllı Kütüphane Sistemi merkezi sunucusu (FastAPI + SQLite).",
        max_body_size=256 * 1024,
        openapi_url=None,
        docs_url=None,
        redoc_url=None,
        lifespan=_configured_lifespan if validate_settings else None,
    )
    register_exception_handlers(app)

    # Etkileşimli belgeleme geliştirme içindir; güvenli oturum origin'inde CDN betikleri çalıştırılmaz.
    local_only = [Depends(require_staff_boundary)]

    @app.get("/openapi.json", include_in_schema=False, dependencies=local_only)
    def openapi_schema(request: Request, settings: AppSettings) -> dict:
        if settings.staff_auth_mode == "secure":
            require_secure_transport(request)
        return app.openapi()

    @app.get("/docs", include_in_schema=False, dependencies=local_only)
    def swagger_docs(settings: AppSettings) -> Response:
        if settings.staff_auth_mode == "secure":
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
        return get_swagger_ui_html(openapi_url="/openapi.json", title=f"{app.title} — Swagger UI")

    @app.get("/redoc", include_in_schema=False, dependencies=local_only)
    def redoc(settings: AppSettings) -> Response:
        if settings.staff_auth_mode == "secure":
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
        return get_redoc_html(openapi_url="/openapi.json", title=f"{app.title} — ReDoc")

    # Açık uç: Pi bağlantı kontrolü için LAN'dan da erişilebilir.
    app.include_router(health.router, prefix=API_PREFIX)

    # Görevli uçları: yalnız loopback (127.0.0.1 / ::1). Kontrol, gövde doğrulamasından önce çalışır.
    app.include_router(auth.router, prefix=API_PREFIX)
    staff_only = [*local_only, Depends(auth.require_staff)]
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


app = create_app(validate_settings=True)
