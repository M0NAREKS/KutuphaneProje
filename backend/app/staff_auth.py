"""Görevli hesabı, kimlik doğrulama oturumu ve SQLite saklama işlemleri."""

import hashlib
import math
import re
import secrets
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

from backend.app.database import open_connection, transaction

LOGIN_ATTEMPTS = 8
LOGIN_WINDOW_SECONDS = 60
SESSION_SECONDS = 8 * 60 * 60
MAX_PASSWORD_LENGTH = 128
USERNAME_PATTERN = re.compile(r"[a-z0-9][a-z0-9_.-]{0,63}", re.ASCII)
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}", re.ASCII)
PASSWORD_HASHER = PasswordHasher(type=Type.ID, time_cost=2, memory_cost=19_456, parallelism=1)
# Bilinmeyen veya devre dışı hesap için parola doğrulama maliyetini koru.
DUMMY_PASSWORD_HASH = PASSWORD_HASHER.hash(secrets.token_urlsafe(32))

AUTH_SCHEMA_STATEMENTS = (
    """
    CREATE TABLE IF NOT EXISTS staff_users (
        id            INTEGER PRIMARY KEY,
        username      TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        is_active     INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS staff_sessions (
        token_hash    TEXT PRIMARY KEY,
        staff_user_id INTEGER NOT NULL REFERENCES staff_users (id) ON DELETE CASCADE,
        expires_at    INTEGER NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_staff_sessions_user ON staff_sessions (staff_user_id)",
    "CREATE INDEX IF NOT EXISTS idx_staff_sessions_expiry ON staff_sessions (expires_at)",
    """
    CREATE TABLE IF NOT EXISTS staff_login_window (
        id            INTEGER PRIMARY KEY CHECK (id = 1),
        started_at    REAL NOT NULL,
        attempts      INTEGER NOT NULL CHECK (attempts > 0)
    )
    """,
)


class LoginRateLimited(Exception):
    def __init__(self, retry_after: int) -> None:
        self.retry_after = retry_after


@dataclass(frozen=True)
class StaffSession:
    username: str
    csrf_token: str


def canonical_username(username: str) -> str:
    value = username.strip()
    if not value.isascii() or not USERNAME_PATTERN.fullmatch(value.lower()):
        raise ValueError("Username must be 1–64 ASCII letters, digits, dots, underscores or hyphens")
    return value.lower()


def provision_staff(
    database_path: Path, username: str, password: str, *, reset_password: bool = False
) -> None:
    username = canonical_username(username)
    if not 15 <= len(password) <= MAX_PASSWORD_LENGTH:
        raise ValueError(f"Password must be 15–{MAX_PASSWORD_LENGTH} characters")
    password_hash = PASSWORD_HASHER.hash(password)
    with open_connection(database_path) as conn, transaction(conn):
        if reset_password:
            row = conn.execute(
                "UPDATE staff_users SET password_hash = ? WHERE username = ? RETURNING id",
                (password_hash, username),
            ).fetchone()
            if row is None:
                raise ValueError("Staff account does not exist")
            conn.execute("DELETE FROM staff_sessions WHERE staff_user_id = ?", (row["id"],))
        else:
            inserted = conn.execute(
                "INSERT INTO staff_users (username, password_hash) VALUES (?, ?) "
                "ON CONFLICT (username) DO NOTHING",
                (username, password_hash),
            ).rowcount
            if not inserted:
                raise ValueError("Staff account already exists")


def set_staff_active(database_path: Path, username: str, *, active: bool) -> None:
    username = canonical_username(username)
    with open_connection(database_path) as conn, transaction(conn):
        row = conn.execute(
            "UPDATE staff_users SET is_active = ? WHERE username = ? RETURNING id",
            (int(active), username),
        ).fetchone()
        if row is None:
            raise ValueError("Staff account does not exist")
        if not active:
            conn.execute("DELETE FROM staff_sessions WHERE staff_user_id = ?", (row["id"],))


def _consume_login_attempt(conn: sqlite3.Connection, now: float) -> None:
    # Tek görevli bilgisayarında hesap ve takma adlardan bağımsız, işlem güvenli limit.
    with transaction(conn):
        row = conn.execute("SELECT started_at, attempts FROM staff_login_window WHERE id = 1").fetchone()
        if row is not None:
            now = max(now, row["started_at"])
        if row is None or now >= row["started_at"] + LOGIN_WINDOW_SECONDS:
            conn.execute(
                "INSERT INTO staff_login_window (id, started_at, attempts) VALUES (1, ?, 1) "
                "ON CONFLICT (id) DO UPDATE SET started_at = excluded.started_at, attempts = 1",
                (now,),
            )
        elif row["attempts"] >= LOGIN_ATTEMPTS:
            raise LoginRateLimited(math.ceil(row["started_at"] + LOGIN_WINDOW_SECONDS - now))
        else:
            conn.execute("UPDATE staff_login_window SET attempts = attempts + 1 WHERE id = 1")


def _digest(purpose: bytes, token: str) -> str:
    return hashlib.sha256(purpose + token.encode("ascii")).hexdigest()


def _token_hash(token: str) -> str:
    return _digest(b"staff-session:", token)


def _valid_token(token: str | None) -> bool:
    return token is not None and TOKEN_PATTERN.fullmatch(token) is not None


def get_staff_session(
    conn: sqlite3.Connection, token: str | None, now: float
) -> StaffSession | None:
    if token is None or not _valid_token(token):
        return None
    row = conn.execute(
        "SELECT staff_users.username FROM staff_sessions "
        "JOIN staff_users ON staff_users.id = staff_sessions.staff_user_id "
        "WHERE token_hash = ? AND expires_at > ? AND staff_users.is_active = 1",
        (_token_hash(token), now),
    ).fetchone()
    return StaffSession(row["username"], _digest(b"staff-csrf:", token)) if row else None


def revoke_staff_session(conn: sqlite3.Connection, token: str | None) -> None:
    if token is not None and _valid_token(token):
        conn.execute("DELETE FROM staff_sessions WHERE token_hash = ?", (_token_hash(token),))


def start_staff_session(
    conn: sqlite3.Connection,
    username: str,
    password: str,
    previous_token: str | None,
    now: float,
) -> tuple[StaffSession, str] | None:
    _consume_login_attempt(conn, now)
    account = conn.execute(
        "SELECT id, password_hash FROM staff_users WHERE username = ? AND is_active = 1",
        (username,),
    ).fetchone()
    stored_hash = account["password_hash"] if account else DUMMY_PASSWORD_HASH
    try:
        PASSWORD_HASHER.verify(stored_hash, password)
    except (VerificationError, InvalidHashError):
        return None
    if account is None:
        return None

    token = secrets.token_urlsafe(32)
    with transaction(conn):
        # Parola doğrulanırken hesap devre dışı bırakılmış veya parola yenilenmiş olabilir.
        confirmed = conn.execute(
            "SELECT 1 FROM staff_users WHERE id = ? AND is_active = 1 AND password_hash = ?",
            (account["id"], stored_hash),
        ).fetchone()
        if confirmed is None:
            return None
        conn.execute("DELETE FROM staff_sessions WHERE expires_at <= ?", (now,))
        revoke_staff_session(conn, previous_token)
        conn.execute(
            "INSERT INTO staff_sessions (token_hash, staff_user_id, expires_at) VALUES (?, ?, ?)",
            (_token_hash(token), account["id"], math.ceil(now + SESSION_SECONDS)),
        )
    return StaffSession(username, _digest(b"staff-csrf:", token)), token
