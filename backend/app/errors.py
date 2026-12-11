"""Servis katmanının fırlattığı iş hataları ve HTTP karşılıkları.

Servisler HTTP bilmez; bu istisnaları fırlatır. main.py'de kayıtlı handler'lar bunları
sözleşmedeki durum kodlarına ve FastAPI'nin {"detail": "..."} biçimine çevirir.
"""

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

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
    # Ayrıntı yalnız sunucu loguna yazılır; istemciye iç bilgi (SQL, yol, anahtar vb.) sızdırılmaz.
    logger.error("Unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _handle_app_error)
    app.add_exception_handler(Exception, _handle_unexpected_error)
