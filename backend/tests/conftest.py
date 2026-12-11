"""Ortak pytest fixture'ları.

Testler gerçek backend/.env dosyasına ve geliştirme veritabanına dokunmaz:
her test geçici bir klasörde kendi .env dosyasını ve veritabanı yolunu kullanır.
API istemcileri, ortak örnek verilerle (seed) yeni kurulmuş bir veritabanıyla başlar.
Sunucu saati `clock` fixture'ı ile sabitlenir; testler zamanı elle ilerletebilir.
"""

from collections.abc import Callable, Iterator
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings, get_settings, load_settings
from backend.app.dependencies import get_now
from backend.app.main import app, create_app
from backend.scripts.seed_db import seed_db

SEED_TIME = datetime(2026, 12, 1, 15, 0, 0, tzinfo=UTC)
TEST_START_TIME = datetime(2026, 12, 2, 10, 0, 0, tzinfo=UTC)

TEST_DEVICE_ID = "GATE_01"
TEST_DEVICE_API_KEY = "ba12" * 16
DEVICE_HEADERS = {"X-Device-Key": TEST_DEVICE_API_KEY}

# Görevli istekleri loopback'ten, Pi istekleri yerel ağdan gelir.
LOOPBACK_CLIENT = ("127.0.0.1", 50000)
LAN_CLIENT = ("192.168.1.50", 50000)


class FakeClock:
    """Testlerde sunucunun 'şimdi' değerini belirleyen sahte saat."""

    def __init__(self, start: datetime) -> None:
        self.now = start

    def advance(self, **delta: float) -> datetime:
        self.now += timedelta(**delta)
        return self.now


@pytest.fixture
def test_env_file(tmp_path: Path) -> Path:
    """Geçici klasörde test anahtarı ve geçici DB yolu içeren bir .env dosyası oluşturur."""
    env_file = tmp_path / ".env"
    database_path = tmp_path / "test_library.db"
    env_file.write_text(
        f"DEVICE_ID={TEST_DEVICE_ID}\n"
        f"DEVICE_API_KEY={TEST_DEVICE_API_KEY}\n"
        "STAFF_AUTH_MODE=development\n"
        f"DATABASE_PATH={database_path}\n",
        encoding="utf-8",
    )
    return env_file


@pytest.fixture
def test_settings(test_env_file: Path) -> Settings:
    """Geçici .env dosyasından yüklenmiş ayarlar."""
    return load_settings(test_env_file)


@pytest.fixture
def seeded_settings(test_settings: Settings) -> Settings:
    """Şeması kurulmuş ve ortak örnek verilerle doldurulmuş geçici veritabanının ayarları."""
    seed_db(test_settings.database_path, now=SEED_TIME)
    return test_settings


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock(TEST_START_TIME)


@pytest.fixture
def _overrides(seeded_settings: Settings, clock: FakeClock) -> Iterator[None]:
    app.dependency_overrides[get_settings] = lambda: seeded_settings
    app.dependency_overrides[get_now] = lambda: clock.now
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def client(_overrides: None) -> Iterator[TestClient]:
    """Ana bilgisayarın kendisinden (loopback) gelen istekleri taklit eden istemci."""
    with TestClient(app, base_url="http://127.0.0.1", client=LOOPBACK_CLIENT) as test_client:
        yield test_client


@pytest.fixture
def lan_client(seeded_settings: Settings, clock: FakeClock) -> Iterator[TestClient]:
    """Yerel ağdaki başka bir makineden (ör. Raspberry Pi) gelen istekleri taklit eden istemci."""
    lan_app = create_app(frontend_dir=None)
    lan_app.dependency_overrides[get_settings] = lambda: replace(seeded_settings, staff_auth_mode="secure")
    lan_app.dependency_overrides[get_now] = lambda: clock.now
    with TestClient(lan_app, base_url="https://192.168.1.5", client=LAN_CLIENT) as test_client:
        yield test_client


@pytest.fixture
def make_client(_overrides: None) -> Iterator[Callable[[str], TestClient]]:
    """Belirli bir istemci adresiyle (ör. ::1) istemci oluşturur."""
    clients: list[TestClient] = []

    def factory(host: str) -> TestClient:
        test_client = TestClient(app, base_url="http://127.0.0.1", client=(host, 50000))
        clients.append(test_client)
        return test_client

    yield factory
    for test_client in clients:
        test_client.close()
