"""Ortak pytest fixture'ları.

Testler gerçek backend/.env dosyasına ve geliştirme veritabanına dokunmaz:
her test geçici bir klasörde kendi .env dosyasını ve veritabanı yolunu kullanır.
API istemcileri, ortak örnek verilerle (seed) yeni kurulmuş bir veritabanıyla başlar.
"""

from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings, get_settings, load_settings
from backend.app.main import app
from backend.scripts.seed_db import seed_db

SEED_TIME = datetime(2026, 12, 1, 15, 0, 0, tzinfo=UTC)

TEST_DEVICE_ID = "GATE_01"
TEST_DEVICE_API_KEY = "test-device-key-not-secret"

# Görevli istekleri loopback'ten, Pi istekleri yerel ağdan gelir.
LOOPBACK_CLIENT = ("127.0.0.1", 50000)
LAN_CLIENT = ("192.168.1.50", 50000)


@pytest.fixture
def test_env_file(tmp_path: Path) -> Path:
    """Geçici klasörde test anahtarı ve geçici DB yolu içeren bir .env dosyası oluşturur."""
    env_file = tmp_path / ".env"
    database_path = tmp_path / "test_library.db"
    env_file.write_text(
        f"DEVICE_ID={TEST_DEVICE_ID}\n"
        f"DEVICE_API_KEY={TEST_DEVICE_API_KEY}\n"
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


def _make_client(settings: Settings, client_address: tuple[str, int]) -> Iterator[TestClient]:
    app.dependency_overrides[get_settings] = lambda: settings
    try:
        with TestClient(app, client=client_address) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def client(seeded_settings: Settings) -> Iterator[TestClient]:
    """Ana bilgisayarın kendisinden (loopback) gelen istekleri taklit eden istemci."""
    yield from _make_client(seeded_settings, LOOPBACK_CLIENT)


@pytest.fixture
def lan_client(seeded_settings: Settings) -> Iterator[TestClient]:
    """Yerel ağdaki başka bir makineden (ör. Raspberry Pi) gelen istekleri taklit eden istemci."""
    yield from _make_client(seeded_settings, LAN_CLIENT)


@pytest.fixture
def make_client(seeded_settings: Settings) -> Iterator:
    """Belirli bir istemci adresiyle (ör. ::1) istemci oluşturur."""
    clients: list[TestClient] = []

    def factory(host: str) -> TestClient:
        app.dependency_overrides[get_settings] = lambda: seeded_settings
        test_client = TestClient(app, client=(host, 50000))
        clients.append(test_client)
        return test_client

    yield factory
    for test_client in clients:
        test_client.close()
    app.dependency_overrides.clear()
