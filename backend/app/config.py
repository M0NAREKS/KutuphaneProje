"""Uygulama ayarları.

Ayarlar backend/.env dosyasından okunur. Dosyanın konumu çalışma dizinine göre değil,
bu modülün konumuna göre açıkça belirlenir; böylece uygulama hangi klasörden
başlatılırsa başlatılsın aynı dosyayı kullanır.

Not: dotenv_values kullanılır; .env içeriği os.environ'a yazılmaz.
"""

import os
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Literal

from dotenv import dotenv_values

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_ENV_FILE = BACKEND_DIR / ".env"
DEFAULT_DATABASE_PATH = BACKEND_DIR / "data" / "library.db"
# Frontend (3. kişinin alanı) depo kökündeki frontend/ klasöründedir; backend yalnız okur ve sunar.
DEFAULT_FRONTEND_DIR = BACKEND_DIR.parent / "frontend"

REQUIRED_KEYS = ("DEVICE_ID", "DEVICE_API_KEY")
DEVICE_ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,64}")
DEVICE_KEY_PATTERN = re.compile(r"[A-Fa-f0-9]{64}")
StaffAuthMode = Literal["secure", "development"]

# İş kuralı sabitleri (docs/api-contract.md).
LOAN_PERIOD_DAYS = 14
DEVICE_ONLINE_TIMEOUT_SECONDS = 30


class ConfigError(Exception):
    """Ayar dosyası eksik veya hatalı olduğunda fırlatılır."""


@dataclass(frozen=True)
class Settings:
    device_id: str
    device_api_key: str = field(repr=False)
    database_path: Path
    staff_auth_mode: StaffAuthMode = "development"


def _clean(value: str | None) -> str:
    return (value or "").strip()


def _resolve_database_path(raw_value: str) -> Path:
    if not raw_value:
        return DEFAULT_DATABASE_PATH
    path = Path(raw_value)
    # Göreli yollar backend/ klasörüne göre çözülür, çalışma dizinine göre değil.
    return path if path.is_absolute() else BACKEND_DIR / path


def load_settings(env_file: Path = DEFAULT_ENV_FILE) -> Settings:
    """Verilen .env dosyasından ayarları yükler ve doğrular."""
    if not env_file.is_file():
        raise ConfigError(
            f"Settings file not found: {env_file}. "
            "Copy backend/.env.example to backend/.env and set a local DEVICE_API_KEY."
        )

    values = dotenv_values(env_file, encoding="utf-8-sig", interpolate=False)

    missing = [key for key in REQUIRED_KEYS if not _clean(values.get(key))]
    if missing:
        raise ConfigError(f"Missing or empty required settings in {env_file}: {', '.join(missing)}")

    mode = _clean(values.get("STAFF_AUTH_MODE", "secure")).lower()
    if mode not in ("secure", "development"):
        raise ConfigError("STAFF_AUTH_MODE must be secure or development")
    device_id = _clean(values.get("DEVICE_ID"))
    device_key = _clean(values.get("DEVICE_API_KEY"))
    if not DEVICE_ID_PATTERN.fullmatch(device_id):
        raise ConfigError("DEVICE_ID must be 1–64 ASCII letters, digits, underscores or hyphens")
    if mode == "secure":
        if not DEVICE_KEY_PATTERN.fullmatch(device_key):
            raise ConfigError("DEVICE_API_KEY must contain exactly 64 hexadecimal characters in secure mode")
        if os.name == "posix" and env_file.stat().st_mode & 0o077:
            raise ConfigError("Secure settings file must be owner-only (chmod 600)")

    return Settings(
        device_id=device_id,
        device_api_key=device_key,
        database_path=_resolve_database_path(_clean(values.get("DATABASE_PATH"))),
        staff_auth_mode=mode,
    )


@lru_cache
def get_settings() -> Settings:
    """Uygulama genelinde kullanılan ayarlar (FastAPI bağımlılığı olarak da kullanılır).

    İlk ihtiyaç anında yüklenir; testler bu bağımlılığı kendi ayarlarıyla değiştirir.
    """
    return load_settings()
