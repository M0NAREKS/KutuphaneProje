"""Servis katmanının fırlattığı iş hataları ve HTTP karşılıkları.

Servisler HTTP bilmez; bu istisnaları fırlatır. main.py'de kayıtlı handler'lar bunları
sözleşmedeki durum kodlarına ve FastAPI'nin {"detail": "..."} biçimine çevirir.
"""

import logging
import sqlite3

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("backend")


class AppError(Exception):
    status_code = 500

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class BusinessRuleError(AppError):
    """İş kuralı ihlali (ör. pasif üyeye ödünç)."""

    status_code = 400


class NotFoundError(AppError):
    status_code = 404


class ConflictError(AppError):
    """Benzersizlik veya durum çakışması."""

    status_code = 409


async def _handle_app_error(_request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, AppError)
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


async def _handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    route = getattr(request.scope.get("route"), "path", "<unresolved>")
    logger.error("Unhandled %s on %s %s", type(exc).__name__, request.method, route)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


async def _handle_sqlite_error(request: Request, exc: Exception) -> JSONResponse:
    code = getattr(exc, "sqlite_errorcode", 0) & 0xFF
    if code in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
        return JSONResponse(status_code=503, headers={"Retry-After": "1"},
                            content={"detail": "Database temporarily busy"})
    return await _handle_unexpected_error(request, exc)


async def _handle_validation_error(_request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    detail = [{key: error[key] for key in ("loc", "msg", "type")} for error in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": detail})


class _SafeErrors:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        started = False

        async def send_response(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, receive, send_response)
        except Exception as exc:
            if started:
                raise
            # Starlette'ın genel hata işleyicisi yanıt verdikten sonra hatayı ASGI sunucusuna
            # yeniden fırlatır. Böylece loga ham istek değerleri içeren traceback girmez.
            response = await _handle_unexpected_error(Request(scope), exc)
            await response(scope, receive, send)


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _handle_app_error)
    app.add_exception_handler(sqlite3.OperationalError, _handle_sqlite_error)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.add_middleware(_SafeErrors)
