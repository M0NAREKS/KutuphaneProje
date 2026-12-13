"""Testler için gerçek uvicorn sunucusunu ayrı bir süreçte, verilen .env dosyasıyla başlatır.

Gerçek backend/.env ve geliştirme veritabanı kullanılmaz. Yalnız 127.0.0.1'e bağlanır.

    python -m backend.tests.server_runner --env-file <yol> --port <port>
"""

import argparse
from pathlib import Path

import uvicorn

from backend.app.config import get_settings, load_settings
from backend.app.main import create_app


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--env-file", type=Path, required=True)
    parser.add_argument("--port", type=int, required=True)
    args = parser.parse_args()

    settings = load_settings(args.env_file)
    app = create_app(frontend_dir=None)
    app.dependency_overrides[get_settings] = lambda: settings
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
