"""Görevli oturum uçları ve görevli API erişim denetimi."""

import json
import logging
import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from backend.app.config import StaffAuthMode
from backend.app.database import open_connection
from backend.app.dependencies import AppSettings, Now
from backend.app.security import require_secure_transport, require_staff_boundary
from backend.app.staff_auth import (
    MAX_PASSWORD_LENGTH,
    SESSION_SECONDS,
    LoginRateLimited,
    StaffSession,
    canonical_username,
    get_staff_session,
    revoke_staff_session,
    start_staff_session,
)

router = APIRouter(prefix="/auth", dependencies=[Depends(require_staff_boundary)])
logger = logging.getLogger(__name__)

SESSION_COOKIE = "__Host-library_staff"
LOGIN_BODY_LIMIT = 4096
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
COOKIE_OPTIONS = {"httponly": True, "secure": True, "samesite": "strict", "path": "/"}


class SessionState(BaseModel):
    mode: StaffAuthMode
    authenticated: bool
    username: str | None
    csrf_token: str | None


def _session_state(mode: StaffAuthMode, session: StaffSession | None) -> SessionState:
    return SessionState(
        mode=mode,
        authenticated=session is not None,
        username=session.username if session else None,
        csrf_token=session.csrf_token if session else None,
    )


def _staff_session(request: Request, settings: AppSettings, now: Now) -> StaffSession | None:
    if settings.staff_auth_mode == "development":
        return None
    require_secure_transport(request)
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    with open_connection(settings.database_path) as conn:
        return get_staff_session(conn, token, now.timestamp())


def require_staff(
    request: Request, response: Response, settings: AppSettings,
    session: Annotated[StaffSession | None, Depends(_staff_session)],
) -> None:
    response.headers["Cache-Control"] = "no-store"
    if settings.staff_auth_mode == "development":
        return
    if session is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Staff authentication required")
    if request.method not in SAFE_METHODS:
        csrf_headers = request.headers.getlist("x-csrf-token")
        if len(csrf_headers) != 1 or not secrets.compare_digest(
            session.csrf_token.encode("ascii"), csrf_headers[0].encode("latin-1")
        ):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Invalid CSRF token")


@router.get("/session")
def session_status(
    response: Response, settings: AppSettings,
    session: Annotated[StaffSession | None, Depends(_staff_session)],
) -> SessionState:
    response.headers["Cache-Control"] = "no-store"
    return _session_state(settings.staff_auth_mode, session)


def _require_auth_enabled(request: Request, settings: AppSettings) -> None:
    if settings.staff_auth_mode == "development":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Staff sign-in is disabled in development mode")
    require_secure_transport(request)


async def _login_credentials(request: Request) -> tuple[str, str]:
    media_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
    if media_type != "application/json":
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "JSON credentials required")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > LOGIN_BODY_LIMIT:
            raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Credentials payload is too large")
        body.extend(chunk)
    try:
        data = json.loads(body)
        if not isinstance(data, dict) or set(data) != {"username", "password"}:
            raise ValueError
        username, password = data["username"], data["password"]
        if not isinstance(username, str) or not isinstance(password, str) or not 1 <= len(password) <= MAX_PASSWORD_LENGTH:
            raise ValueError
        # Tek başına UTF-16 vekil karakterleri parola doğrulayıcıya iletme.
        password.encode("utf-8")
        return canonical_username(username), password
    except (ValueError, RecursionError):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Invalid credentials format") from None


def _login(
    settings: AppSettings, now: Now, username: str, password: str, previous_token: str | None,
) -> tuple[StaffSession, str] | None:
    with open_connection(settings.database_path) as conn:
        return start_staff_session(conn, username, password, previous_token, now.timestamp())


@router.post("/login", dependencies=[Depends(_require_auth_enabled)])
async def login(request: Request, response: Response, settings: AppSettings, now: Now) -> SessionState:
    username, password = await _login_credentials(request)
    try:
        result = await run_in_threadpool(_login, settings, now, username, password, request.cookies.get(SESSION_COOKIE))
    except LoginRateLimited as exc:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, "Too many sign-in attempts",
            headers={"Retry-After": str(exc.retry_after), "Cache-Control": "no-store"},
        ) from None
    if result is None:
        logger.info("Staff sign-in rejected")
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Invalid staff credentials", headers={"Cache-Control": "no-store"}
        )

    session, token = result
    logger.info("Staff sign-in succeeded")
    response.set_cookie(SESSION_COOKIE, token, max_age=SESSION_SECONDS, **COOKIE_OPTIONS)
    response.headers["Cache-Control"] = "no-store"
    return _session_state(settings.staff_auth_mode, session)


@router.post(
    "/logout", status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(_require_auth_enabled), Depends(require_staff)],
)
def logout(request: Request, response: Response, settings: AppSettings) -> None:
    with open_connection(settings.database_path) as conn:
        revoke_staff_session(conn, request.cookies.get(SESSION_COOKIE))
    response.delete_cookie(SESSION_COOKIE, **COOKIE_OPTIONS)
    logger.info("Staff signed out")
