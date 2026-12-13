"""Görevli güvenlik sınırı, oturum yaşam döngüsü ve sırların saklanması."""

import logging
import os
import re
import sys
import warnings
from dataclasses import replace
from getpass import GetPassWarning
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.config import ConfigError, Settings, get_settings, load_settings
from backend.app.database import open_connection
from backend.app.dependencies import get_now
from backend.app.main import create_app
from backend.app.routers.auth import SESSION_COOKIE
from backend.app.staff_auth import (
    LOGIN_ATTEMPTS,
    LOGIN_WINDOW_SECONDS,
    SESSION_SECONDS,
    provision_staff,
    set_staff_active,
)
from backend.scripts import create_staff
from backend.tests.conftest import DEVICE_HEADERS, LAN_CLIENT, LOOPBACK_CLIENT, FakeClock

BASE = "https://127.0.0.1"
AUTH = "/api/v1/auth"
BOOKS = "/api/v1/books"
HEARTBEAT = "/api/v1/devices/heartbeat"
HEARTBEAT_PAYLOAD = {"device_id": "GATE_01", "reader_mode": "MOCK"}
PASSWORD = "Example only: a staff passphrase"
BOOK_PAYLOAD = {"title": "A new book", "author": "Auth test"}


def make_app(settings: Settings, clock: FakeClock, *, startup: bool = False):
    app = create_app(validate_settings=startup)
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_now] = lambda: clock.now
    return app


@pytest.fixture
def secure_settings(seeded_settings: Settings) -> Settings:
    settings = replace(seeded_settings, staff_auth_mode="secure")
    provision_staff(settings.database_path, "Alice", PASSWORD)
    return settings


@pytest.fixture
def secure_client(secure_settings: Settings, clock: FakeClock):
    with TestClient(make_app(secure_settings, clock), base_url=BASE, client=LOOPBACK_CLIENT) as client:
        yield client


def login(client: TestClient, username: str = "alice", password: str = PASSWORD):
    return client.post(f"{AUTH}/login", json={"username": username, "password": password})


def test_secure_staff_session_csrf_and_logout(secure_client: TestClient) -> None:
    c = secure_client
    assert c.get(BOOKS).status_code == 401
    session = c.get(f"{AUTH}/session")
    assert session.json() == {"mode": "secure", "authenticated": False, "username": None, "csrf_token": None}
    assert session.headers["cache-control"] == "no-store"

    signed_in = login(c, "ALICE")
    assert signed_in.status_code == 200
    cookie = signed_in.headers["set-cookie"]
    assert cookie.startswith(f"{SESSION_COOKIE}=")
    assert "HttpOnly" in cookie and "Secure" in cookie and "SameSite=strict" in cookie
    assert "Path=/" in cookie and f"Max-Age={SESSION_SECONDS}" in cookie and "Domain=" not in cookie
    csrf = signed_in.json()["csrf_token"]
    assert re.fullmatch(r"[a-f0-9]{64}", csrf)
    assert c.get(f"{AUTH}/session").json() == {
        "mode": "secure", "authenticated": True, "username": "alice", "csrf_token": csrf,
    }
    assert c.get(BOOKS).status_code == 200
    assert c.get(BOOKS).headers["cache-control"] == "no-store"
    assert c.post(BOOKS, json=BOOK_PAYLOAD).status_code == 403
    assert c.post(BOOKS, json=BOOK_PAYLOAD, headers={"X-CSRF-Token": "oops"}).status_code == 403
    assert c.post(BOOKS, json=BOOK_PAYLOAD, headers={"X-CSRF-Token": csrf}).status_code == 201
    assert c.post(f"{AUTH}/logout").status_code == 403
    token = c.cookies[SESSION_COOKIE]
    assert c.post(f"{AUTH}/logout", headers={"X-CSRF-Token": csrf}).status_code == 204
    assert c.get(BOOKS, headers={"Cookie": f"{SESSION_COOKIE}={token}"}).status_code == 401


def test_secure_credentials_and_session_tokens_are_not_stored_in_plaintext(
    secure_client: TestClient, secure_settings: Settings,
) -> None:
    provision_staff(secure_settings.database_path, "bob", PASSWORD)
    assert login(secure_client).status_code == 200
    token = secure_client.cookies[SESSION_COOKIE]
    with open_connection(secure_settings.database_path) as conn:
        hashes = [row["password_hash"] for row in conn.execute("SELECT password_hash FROM staff_users")]
        sessions = conn.execute("SELECT token_hash FROM staff_sessions").fetchall()
    assert len(hashes) == 2 and hashes[0] != hashes[1]
    assert all(value.startswith("$argon2id$") and PASSWORD not in value for value in hashes)
    assert len(sessions) == 1 and sessions[0]["token_hash"] != token
    assert re.fullmatch(r"[a-f0-9]{64}", sessions[0]["token_hash"])


def test_session_rotation_expiry_and_password_reset(
    secure_client: TestClient, secure_settings: Settings, clock: FakeClock,
) -> None:
    c = secure_client
    assert login(c).status_code == 200
    old_token = c.cookies[SESSION_COOKIE]
    assert login(c).status_code == 200
    assert c.cookies[SESSION_COOKIE] != old_token
    assert c.get(BOOKS, headers={"Cookie": f"{SESSION_COOKIE}={old_token}"}).status_code == 401

    clock.advance(seconds=SESSION_SECONDS)
    assert c.get(BOOKS).status_code == 401
    assert login(c).status_code == 200
    new_password = "An example of a new staff passphrase"
    provision_staff(secure_settings.database_path, "alice", new_password, reset_password=True)
    assert c.get(BOOKS).status_code == 401
    assert login(c).status_code == 401
    assert login(c, password=new_password).status_code == 200

    set_staff_active(secure_settings.database_path, "alice", active=False)
    assert c.get(BOOKS).status_code == 401
    assert login(c, password=new_password).status_code == 401
    set_staff_active(secure_settings.database_path, "alice", active=True)
    assert c.get(BOOKS).status_code == 401
    assert login(c, password=new_password).status_code == 200


def test_login_rate_limit_survives_app_restart_and_applies_across_usernames(
    secure_client: TestClient, secure_settings: Settings, clock: FakeClock,
) -> None:
    for index in range(LOGIN_ATTEMPTS):
        username = "alice" if index % 2 else f"unknown{index}"
        response = login(secure_client, username, "incorrect")
        assert response.status_code == 401
        assert response.json() == {"detail": "Invalid staff credentials"}
    with TestClient(make_app(secure_settings, clock), base_url=BASE, client=LOOPBACK_CLIENT) as restarted:
        limited = login(restarted)
        assert limited.status_code == 429
        assert int(limited.headers["Retry-After"]) == LOGIN_WINDOW_SECONDS
        clock.advance(seconds=LOGIN_WINDOW_SECONDS)
        assert login(restarted).status_code == 200


def test_older_login_timestamp_cannot_reset_full_rate_window(secure_client, clock):
    for _ in range(LOGIN_ATTEMPTS):
        assert login(secure_client, password="incorrect").status_code == 401
    clock.advance(seconds=-1)
    blocked = login(secure_client)
    assert blocked.status_code == 429
    assert blocked.headers["retry-after"] == str(LOGIN_WINDOW_SECONDS)


def test_secure_staff_and_device_routes_require_tls_and_preserve_lan_boundary(
    secure_settings: Settings, clock: FakeClock, secure_client: TestClient,
) -> None:
    app = make_app(secure_settings, clock)
    with TestClient(app, base_url="http://127.0.0.1", client=LOOPBACK_CLIENT) as plaintext:
        assert plaintext.get("/api/v1/health").status_code == 200
        assert login(plaintext).status_code == 403
        assert plaintext.get(BOOKS).status_code == 403
        assert plaintext.post(HEARTBEAT, headers={**DEVICE_HEADERS, "X-Forwarded-Proto": "https"},
                              json=HEARTBEAT_PAYLOAD).status_code == 403

    assert login(secure_client).status_code == 200
    token = secure_client.cookies[SESSION_COOKIE]
    with TestClient(app, base_url=BASE, client=LAN_CLIENT) as lan:
        assert lan.get("/").status_code == 403
        assert lan.get("/docs").status_code == 403
        assert lan.get(f"{AUTH}/session").status_code == 403
        assert lan.get(BOOKS, headers={"Cookie": f"{SESSION_COOKIE}={token}"}).status_code == 403
        assert lan.post(HEARTBEAT, json=HEARTBEAT_PAYLOAD).status_code == 401
        assert lan.post(HEARTBEAT, headers=DEVICE_HEADERS, json=HEARTBEAT_PAYLOAD).status_code == 200
        duplicate = [*DEVICE_HEADERS.items(), ("X-Device-Key", "also-supplied")]
        assert lan.post(HEARTBEAT, headers=duplicate, json=HEARTBEAT_PAYLOAD).status_code == 401

    assert secure_client.get("/docs").status_code == 404
    assert secure_client.get("/openapi.json").status_code == 200
    landing = secure_client.get("/")
    assert landing.status_code == 200
    assert "frame-ancestors 'none'" in landing.headers["content-security-policy"]


@pytest.mark.parametrize("headers", [
    {"Host": "untrusted-host.test"},
    {"Host": ""},
    {"Origin": "https://other.test"},
    {"Origin": "null"},
    {"Sec-Fetch-Site": "cross-site"},
    {"X-Forwarded-For": "127.0.0.1"},
])
def test_secure_staff_blocks_wrong_origin_even_with_valid_session(
    secure_client: TestClient, headers: dict[str, str],
) -> None:
    c = secure_client
    csrf = login(c).json()["csrf_token"]
    assert c.post(BOOKS, json=BOOK_PAYLOAD, headers={**headers, "X-CSRF-Token": csrf}).status_code == 403
    assert c.post(f"{AUTH}/login", json={"username": "alice", "password": PASSWORD}, headers=headers).status_code == 403
    assert all(book["title"] != BOOK_PAYLOAD["title"] for book in c.get(BOOKS).json())


def test_development_mode_stays_local_and_blocks_cross_origin_writes(
    client: TestClient, seeded_settings: Settings, clock: FakeClock,
) -> None:
    assert client.get(f"{AUTH}/session").json() == {
        "mode": "development", "authenticated": False, "username": None, "csrf_token": None,
    }
    assert client.post(BOOKS, json=BOOK_PAYLOAD).status_code == 201
    assert client.post(BOOKS, json=BOOK_PAYLOAD, headers={"Origin": "http://elsewhere.test"}).status_code == 403
    assert client.post(BOOKS, json=BOOK_PAYLOAD, headers={"Host": "untrusted-host.test"}).status_code == 403
    assert login(client).status_code == 404
    with TestClient(make_app(seeded_settings, clock), base_url=BASE, client=LAN_CLIENT) as lan:
        assert lan.post(HEARTBEAT, headers=DEVICE_HEADERS, json=HEARTBEAT_PAYLOAD).status_code == 403


def test_login_input_never_echoes_password_or_logs_it(secure_client: TestClient, caplog) -> None:
    bad_secret = "EXAMPLE-PRIVATE-INPUT"
    caplog.set_level(logging.INFO, logger="backend.app.routers.auth")
    wrong_type = secure_client.post(f"{AUTH}/login", json={"username": "alice", "password": [bad_secret]})
    assert wrong_type.status_code == 422
    too_large = secure_client.post(f"{AUTH}/login", json={"username": "alice", "password": bad_secret * 4096})
    assert too_large.status_code == 413
    cross_origin_form = secure_client.post(f"{AUTH}/login", data={"username": "alice", "password": bad_secret})
    assert cross_origin_form.status_code == 415
    invalid_login = login(secure_client, password=bad_secret)
    assert invalid_login.status_code == 401
    assert all(bad_secret not in response.text for response in (wrong_type, too_large, cross_origin_form, invalid_login))
    assert not any(bad_secret in record.getMessage() for record in caplog.records)
    assert "Staff sign-in rejected" in caplog.text


@pytest.mark.parametrize(("mode", "device_id", "key"), [
    ("secure", "GATE_01", "replace_with_local_key"),
    ("secure", "bad id", "af41" * 16),
    ("secrue", "GATE_01", "af41" * 16),
])
def test_secure_configuration_validates_without_disclosing_key(
    tmp_path: Path, mode: str, device_id: str, key: str,
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(f"STAFF_AUTH_MODE={mode}\nDEVICE_ID={device_id}\nDEVICE_API_KEY={key}\n", encoding="utf-8")
    env_file.chmod(0o600)
    with pytest.raises(ConfigError) as error:
        load_settings(env_file)
    assert key not in str(error.value)


def test_config_defaults_to_secure_and_hides_api_key(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    key = "af41" * 16
    env_file.write_text(f"DEVICE_ID=GATE_01\nDEVICE_API_KEY={key}\n", encoding="utf-8")
    env_file.chmod(0o600)
    settings = load_settings(env_file)
    assert settings.staff_auth_mode == "secure"
    assert key not in repr(settings)


@pytest.mark.skipif(os.name != "posix", reason="POSIX file modes are unavailable on Windows")
def test_secure_config_rejects_group_or_world_access(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(f"DEVICE_ID=GATE_01\nDEVICE_API_KEY={'af41' * 16}\n", encoding="utf-8")
    env_file.chmod(0o644)
    with pytest.raises(ConfigError, match="owner-only"):
        load_settings(env_file)


def test_configured_app_rejects_invalid_settings_at_startup(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("DEVICE_ID=GATE_01\nDEVICE_API_KEY=invalid\n", encoding="utf-8")
    app = create_app(validate_settings=True)
    app.dependency_overrides[get_settings] = lambda: load_settings(env_file)
    with pytest.raises(ConfigError, match="64 hexadecimal characters"), TestClient(app):
        pytest.fail("Invalid settings must be rejected before accepting requests")


def test_staff_creation_disallows_echoing_password_input(
    test_env_file: Path, seeded_settings: Settings, monkeypatch: pytest.MonkeyPatch, capsys,
) -> None:
    def echoing_getpass(_prompt: str) -> str:
        warnings.warn("Echoing credentials is unsafe", GetPassWarning)
        pytest.fail("Interactive password entry must stop before an echoing fallback")

    monkeypatch.setattr(sys, "argv", ["create_staff", "alice", "--env-file", str(test_env_file)])
    monkeypatch.setattr(create_staff.getpass, "getpass", echoing_getpass)
    with pytest.raises(SystemExit) as error:
        create_staff.main()
    assert error.value.code == 2
    assert "A terminal with hidden password input is required" in capsys.readouterr().err
    with open_connection(seeded_settings.database_path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM staff_users").fetchone()[0] == 0
