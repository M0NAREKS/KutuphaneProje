"""Uygulama ayarları.

Ayarlar backend/.env dosyasından okunur. Dosyanın konumu çalışma dizinine göre değil,
bu modülün konumuna göre açıkça belirlenir; böylece uygulama hangi klasörden
başlatılırsa başlatılsın aynı dosyayı kullanır.

Not: dotenv_values kullanılır; .env içeriği os.environ'a yazılmaz.
"""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import dotenv_values

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_ENV_FILE = BACKEND_DIR / ".env"
DEFAULT_DATABASE_PATH = BACKEND_DIR / "data" / "library.db"
# Frontend (3. kişinin alanı) depo kökündeki frontend/ klasöründedir; backend yalnız okur ve sunar.
DEFAULT_FRONTEND_DIR = BACKEND_DIR.parent / "frontend"

REQUIRED_KEYS = ("DEVICE_ID", "DEVICE_API_KEY")

# İş kuralı sabitleri (docs/api-contract.md).
LOAN_PERIOD_DAYS = 14
DEVICE_ONLINE_TIMEOUT_SECONDS = 30


class ConfigError(Exception):
    """Ayar dosyası eksik veya hatalı olduğunda fırlatılır."""


@dataclass(frozen=True)
class Settings:
    device_id: str
    device_api_key: str
    database_path: Path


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

    values = dotenv_values(env_file, encoding="utf-8")

    missing = [key for key in REQUIRED_KEYS if not _clean(values.get(key))]
    if missing:
        raise ConfigError(f"Missing or empty required settings in {env_file}: {', '.join(missing)}")

    return Settings(
        device_id=_clean(values.get("DEVICE_ID")),
        device_api_key=_clean(values.get("DEVICE_API_KEY")),
        database_path=_resolve_database_path(_clean(values.get("DATABASE_PATH"))),
    )


@lru_cache
def get_settings() -> Settings:
    """Uygulama genelinde kullanılan ayarlar (FastAPI bağımlılığı olarak da kullanılır).

    İlk ihtiyaç anında yüklenir; testler bu bağımlılığı kendi ayarlarıyla değiştirir.
    """
    return load_settings()
