"""Ortak pytest fixture'ları.

Testler gerçek backend/.env dosyasına ve geliştirme veritabanına dokunmaz:
her test geçici bir klasörde kendi .env dosyasını ve veritabanı yolunu kullanır.
"""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings, get_settings, load_settings
from backend.app.main import app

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


def _make_client(settings: Settings, client_address: tuple[str, int]) -> Iterator[TestClient]:
    app.dependency_overrides[get_settings] = lambda: settings
    try:
        with TestClient(app, client=client_address) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def client(test_settings: Settings) -> Iterator[TestClient]:
    """Ana bilgisayarın kendisinden (loopback) gelen istekleri taklit eden istemci."""
    yield from _make_client(test_settings, LOOPBACK_CLIENT)


@pytest.fixture
def lan_client(test_settings: Settings) -> Iterator[TestClient]:
    """Yerel ağdaki başka bir makineden (ör. Raspberry Pi) gelen istekleri taklit eden istemci."""
    yield from _make_client(test_settings, LAN_CLIENT)
