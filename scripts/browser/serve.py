"""Serve the production staff pages and API against a temporary SQLite database."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn

from backend.app.config import Settings, get_settings
from backend.app.main import create_app
from backend.scripts.seed_db import seed_db


def main() -> None:
    with TemporaryDirectory(prefix="library-browser-") as temporary_dir:
        settings = Settings(
            device_id="GATE_01",
            device_api_key=os.environ["BROWSER_TEST_DEVICE_KEY"],
            database_path=Path(temporary_dir) / "library.db",
        )
        seed_db(settings.database_path)
        app = create_app()
        app.dependency_overrides[get_settings] = lambda: settings
        uvicorn.run(app, host="127.0.0.1", port=8765, proxy_headers=False, log_level="warning")


if __name__ == "__main__":
    main()
