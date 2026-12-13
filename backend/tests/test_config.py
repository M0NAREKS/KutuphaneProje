"""Aşama 0: .env yükleme ve ayar testleri."""

import os
from pathlib import Path

import pytest

from backend.app.config import (
    BACKEND_DIR,
    DEFAULT_DATABASE_PATH,
    DEFAULT_ENV_FILE,
    ConfigError,
    load_settings,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def _write_env(path: Path, content: str) -> Path:
    path.write_text(content + "STAFF_AUTH_MODE=development\n", encoding="utf-8")
    return path


def test_backend_dir_points_to_backend_folder() -> None:
    assert BACKEND_DIR == REPO_ROOT / "backend"


def test_default_env_file_location_is_explicit() -> None:
    # .env konumu çalışma dizinine göre değil, açıkça backend/.env olarak belirlenir.
    assert DEFAULT_ENV_FILE.is_absolute()
    assert DEFAULT_ENV_FILE == REPO_ROOT / "backend" / ".env"


def test_load_settings_reads_values(tmp_path: Path) -> None:
    env_file = _write_env(
        tmp_path / ".env",
        "DEVICE_ID=GATE_01\nDEVICE_API_KEY=abc123\n",
    )

    settings = load_settings(env_file)

    assert settings.device_id == "GATE_01"
    assert settings.device_api_key == "abc123"


def test_load_settings_strips_whitespace(tmp_path: Path) -> None:
    env_file = _write_env(
        tmp_path / ".env",
        "DEVICE_ID=  GATE_01  \nDEVICE_API_KEY=  abc123  \n",
    )

    settings = load_settings(env_file)

    assert settings.device_id == "GATE_01"
    assert settings.device_api_key == "abc123"


def test_default_database_path_is_under_backend_data(tmp_path: Path) -> None:
    env_file = _write_env(tmp_path / ".env", "DEVICE_ID=GATE_01\nDEVICE_API_KEY=abc123\n")

    settings = load_settings(env_file)

    assert settings.database_path == DEFAULT_DATABASE_PATH
    assert DEFAULT_DATABASE_PATH.parent == REPO_ROOT / "backend" / "data"


def test_relative_database_path_is_resolved_from_backend_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_file = _write_env(
        tmp_path / ".env",
        "DEVICE_ID=GATE_01\nDEVICE_API_KEY=abc123\nDATABASE_PATH=data/other.db\n",
    )
    # Çalışma dizini değişse bile göreli yol backend/ klasörüne göre çözülmeli.
    monkeypatch.chdir(tmp_path)

    settings = load_settings(env_file)

    assert settings.database_path == BACKEND_DIR / "data" / "other.db"


def test_absolute_database_path_is_kept(tmp_path: Path) -> None:
    database_path = tmp_path / "custom.db"
    env_file = _write_env(
        tmp_path / ".env",
        f"DEVICE_ID=GATE_01\nDEVICE_API_KEY=abc123\nDATABASE_PATH={database_path}\n",
    )

    settings = load_settings(env_file)

    assert settings.database_path == database_path


def test_missing_env_file_raises(tmp_path: Path) -> None:
    with pytest.raises(ConfigError):
        load_settings(tmp_path / "missing.env")


@pytest.mark.parametrize(
    "content",
    [
        "DEVICE_API_KEY=abc123\n",
        "DEVICE_ID=GATE_01\n",
        "DEVICE_ID=\nDEVICE_API_KEY=abc123\n",
        "DEVICE_ID=GATE_01\nDEVICE_API_KEY=   \n",
    ],
    ids=["no-device-id", "no-api-key", "empty-device-id", "blank-api-key"],
)
def test_missing_or_empty_required_value_raises(tmp_path: Path, content: str) -> None:
    env_file = _write_env(tmp_path / ".env", content)

    with pytest.raises(ConfigError):
        load_settings(env_file)


def test_load_settings_does_not_modify_process_environment(tmp_path: Path) -> None:
    env_file = _write_env(
        tmp_path / ".env",
        "DEVICE_ID=GATE_01\nDEVICE_API_KEY=key-that-must-not-leak\n",
    )
    before = dict(os.environ)

    load_settings(env_file)

    assert dict(os.environ) == before


def test_env_file_with_utf8_bom_is_read(tmp_path: Path) -> None:
    # Windows PowerShell 5.1 "Set-Content -Encoding utf8" dosyanın başına BOM ekler.
    env_file = tmp_path / ".env"
    env_file.write_bytes(
        "﻿# yorum satırı\nDEVICE_ID=GATE_01\nDEVICE_API_KEY=abc123\nSTAFF_AUTH_MODE=development\n".encode("utf-8")
    )

    settings = load_settings(env_file)

    assert settings.device_id == "GATE_01"
    assert settings.device_api_key == "abc123"


def test_env_file_with_bom_on_first_key_is_read(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_bytes("﻿DEVICE_ID=GATE_01\nDEVICE_API_KEY=abc123\nSTAFF_AUTH_MODE=development\n".encode("utf-8"))

    assert load_settings(env_file).device_id == "GATE_01"


def test_env_example_has_required_contract_values() -> None:
    env_example = REPO_ROOT / "backend" / ".env.example"

    settings = load_settings(env_example)

    assert settings.device_id == "GATE_01"
    assert settings.device_api_key == "replace_with_local_key"
