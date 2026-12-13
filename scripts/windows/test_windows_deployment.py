"""Windows NTFS ve yerel süreçleriyle kurulum regresyonları."""

import json
import os
import shutil
import socket
import sqlite3
import subprocess
from contextlib import closing
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Native Windows deployment")
ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def site(tmp_path):
    path = tmp_path / "staff site with spaces"
    ignore = shutil.ignore_patterns(".env", ".staff-runtime", "windows-listener.json", "*.db*",
                                    "*.sqlite3*", "__pycache__", ".pytest_cache")
    for component in ("backend", "frontend", "scripts/windows"):
        shutil.copytree(ROOT / component, path / component, ignore=ignore)
    yield path
    if (path / ".venv-backend/Scripts/python.exe").exists():
        command(path, "Stop", check=False)


def command(site, action, *parameters, check=True):
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
         str(site / "scripts/windows/staff.ps1"), action, *parameters],
        cwd=site, capture_output=True, encoding="utf-8", errors="replace", timeout=120,
    )
    if check:
        assert result.returncode == 0, result.stdout + result.stderr
    return result


def test_native_install_repeat_upgrade_and_graceful_restart(site):
    import httpx
    from backend.app.migrations import SCHEMA_VERSION

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = str(listener.getsockname()[1])

    command(site, "Install", "-Development", "-Port", port)
    config = site / "backend/.env"
    listener = site / "backend/windows-listener.json"
    database = site / "backend/data/library.db"
    saved_config, saved_listener = config.read_bytes(), listener.read_bytes()

    # Önceki sürüm şemasından bir kopya oluşturur; çalışan kuruluma dokunulmaz.
    if SCHEMA_VERSION >= 3:
        with closing(sqlite3.connect(database)) as conn, conn:
            conn.execute("DROP TABLE device_health")
            conn.execute("PRAGMA user_version = 2")
            conn.execute("INSERT INTO books (title, author) VALUES ('Preserved book', 'Test')")
    else:
        with closing(sqlite3.connect(database)) as conn, conn:
            for table in ("staff_sessions", "staff_login_window", "staff_users"):
                conn.execute(f"DROP TABLE {table}")
            conn.execute("PRAGMA user_version = 1")
            conn.execute("INSERT INTO books (title, author) VALUES ('Preserved book', 'Test')")

    command(site, "Install")
    command(site, "Install")
    assert config.read_bytes() == saved_config
    assert listener.read_bytes() == saved_listener
    assert "validated" in command(site, "Check").stdout
    backup, = list((site / "backend/.staff-runtime/backups").glob("*.sqlite3"))
    with closing(sqlite3.connect(backup)) as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION - 1
        assert conn.execute("SELECT title FROM books").fetchone()[0] == "Preserved book"
    with closing(sqlite3.connect(database)) as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
        assert conn.execute("SELECT title FROM books").fetchone()[0] == "Preserved book"

    assert command(site, "Firewall", "-GateAddress", "192.168.1.40", check=False).returncode != 0
    command(site, "Start")
    assert "running" in command(site, "Status").stdout
    state = site / "backend/.staff-runtime/server.json"
    first_run = json.loads(state.read_text())["run"]
    command(site, "Start")
    assert json.loads(state.read_text())["run"] == first_run
    assert command(site, "Install", check=False).returncode != 0
    with httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False) as client:
        assert client.get("/api/v1/health").json() == {"status": "ok"}
        assert client.get("/api/v1/books").json()[0]["title"] == "Preserved book"
    command(site, "Restart")
    assert json.loads(state.read_text())["run"] != first_run
    assert httpx.get(f"http://127.0.0.1:{port}/api/v1/health", trust_env=False).is_success
    command(site, "Stop")
    command(site, "Stop")
    assert "stopped" in command(site, "Status").stdout

    # Geliştirme profili, elle yanlışlıkla LAN dinlemesine çevrilse bile başlamaz.
    options = json.loads(listener.read_text())
    options["host"] = "0.0.0.0"
    listener.write_text(json.dumps(options))
    assert command(site, "Start", check=False).returncode != 0
