"""Serve the production staff pages and API against a temporary SQLite database."""

import argparse
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import uvicorn

from backend.app.config import Settings, get_settings
from backend.app.main import create_app
from backend.scripts.seed_db import seed_db


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--secure", action="store_true")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="library-browser-") as temporary_dir:
        directory = Path(temporary_dir)
        settings = Settings(
            device_id="GATE_01",
            device_api_key=os.environ["BROWSER_TEST_DEVICE_KEY"],
            database_path=directory / "library.db",
            staff_auth_mode="secure" if args.secure else "development",
        )
        seed_db(settings.database_path)
        app = create_app()
        app.dependency_overrides[get_settings] = lambda: settings
        tls = {}
        if args.secure:
            from backend.app.staff_auth import provision_staff

            provision_staff(settings.database_path, "browser-staff", os.environ["BROWSER_TEST_STAFF_PASSWORD"])
            certificate = directory / "server.crt"
            key = directory / "server.key"
            subprocess.run(
                ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                 "-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost,IP:127.0.0.1",
                 "-keyout", str(key), "-out", str(certificate)],
                check=True, capture_output=True,
            )
            tls = {"ssl_keyfile": str(key), "ssl_certfile": str(certificate)}
        uvicorn.run(app, host="127.0.0.1", port=8766 if args.secure else 8765,
                    proxy_headers=False, log_level="warning", **tls)


if __name__ == "__main__":
    main()
