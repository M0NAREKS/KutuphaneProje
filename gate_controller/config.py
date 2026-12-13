import math
import os
import re
from dataclasses import dataclass, field
from ipaddress import ip_address
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import dotenv_values

GATE_DIR = Path(__file__).resolve().parent
DEFAULT_ENV_FILE = GATE_DIR / ".env"
DEFAULT_QUEUE_PATH = GATE_DIR / "storage" / "events.db"
DEFAULT_LOG_PATH = GATE_DIR / "logs" / "gate_controller.log"
DEFAULT_STATUS_PATH = GATE_DIR / "storage" / "status.json"


def _local_path(value: str) -> Path:
    path = Path(value).expanduser()
    return path if path.is_absolute() else GATE_DIR / path


def _is_loopback(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        return ip_address(host).is_loopback
    except ValueError:
        return False


def read_environment(env_file: Path) -> dict[str, str]:
    values = {key: value for key, value in dotenv_values(env_file).items() if value is not None}
    values.update(os.environ)
    return values


@dataclass(frozen=True)
class Config:
    device_id: str = "GATE_01"
    device_api_key: str = field(default="replace_with_local_key", repr=False)
    api_base_url: str = "http://127.0.0.1:8000"
    reader_mode: str = "MOCK"
    http_timeout_seconds: float = 2
    heartbeat_interval_seconds: float = 10
    event_retry_interval_seconds: float = 5
    tag_batch_window_ms: int = 500
    tag_absence_reset_seconds: float = 2
    green_led_duration_seconds: float = 2
    red_led_duration_seconds: float = 3
    buzzer_duration_seconds: float = 3
    short_blink_seconds: float = 0.2
    event_queue_path: Path = DEFAULT_QUEUE_PATH
    log_path: Path = DEFAULT_LOG_PATH
    tls_ca_file: Path | None = None
    status_path: Path = DEFAULT_STATUS_PATH

    @classmethod
    def from_env(cls, env_file: Path = DEFAULT_ENV_FILE, *, mode: str | None = None) -> "Config":
        defaults = cls()
        values = read_environment(env_file)

        def setting(name: str, default: object) -> str:
            value = values.get(name, str(default)).strip()
            if not value:
                raise ValueError(f"{name} must not be empty")
            return value

        def number(name: str, default: float, *, allow_zero: bool = False) -> float:
            try:
                value = float(setting(name, default))
            except ValueError as exc:
                raise ValueError(f"{name} must be a number") from exc
            if not math.isfinite(value) or value < 0 or (not allow_zero and value == 0):
                requirement = "nonnegative" if allow_zero else "positive"
                raise ValueError(f"{name} must be a finite {requirement} number")
            return value

        api_base_url = setting("API_BASE_URL", defaults.api_base_url)
        try:
            url = urlsplit(api_base_url)
            port = url.port
        except ValueError:
            raise ValueError("API_BASE_URL must be a valid HTTP(S) origin") from None
        if (
            url.scheme not in {"http", "https"} or not url.hostname or port == 0
            or url.username is not None or url.path not in {"", "/"}
            or "?" in api_base_url or "#" in api_base_url or "\\" in api_base_url
            or any(ord(char) < 33 or ord(char) == 127 for char in api_base_url)
        ):
            raise ValueError("API_BASE_URL must be an HTTP(S) origin without credentials")
        if url.scheme == "http" and not _is_loopback(url.hostname):
            raise ValueError("API_BASE_URL requires HTTPS outside loopback")

        device_api_key = setting("DEVICE_API_KEY", defaults.device_api_key)
        if (
            device_api_key == defaults.device_api_key
            or len(device_api_key) > 128
            or any(not 33 <= ord(char) <= 126 for char in device_api_key)
        ):
            raise ValueError("DEVICE_API_KEY must be a non-placeholder ASCII key")
        if url.scheme == "https" and not re.fullmatch(r"[a-fA-F0-9]{64}", device_api_key):
            raise ValueError("DEVICE_API_KEY must have 64 hexadecimal characters for HTTPS")

        device_id = setting("DEVICE_ID", defaults.device_id)
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", device_id):
            raise ValueError("DEVICE_ID must be 1–64 ASCII letters, digits, underscores or hyphens")

        ca_file = values.get("TLS_CA_FILE", "").strip()
        tls_ca_file = _local_path(ca_file) if ca_file else None
        if tls_ca_file is not None and (url.scheme != "https" or not tls_ca_file.is_file()):
            raise ValueError("TLS_CA_FILE must point to a PEM CA file and requires HTTPS")
        reader_mode = (mode or setting("READER_MODE", defaults.reader_mode)).upper()
        if reader_mode not in {"MOCK", "REAL"}:
            raise ValueError("READER_MODE must be MOCK or REAL")
        try:
            tag_batch_window_ms = int(setting("TAG_BATCH_WINDOW_MS", defaults.tag_batch_window_ms))
        except ValueError as exc:
            raise ValueError("TAG_BATCH_WINDOW_MS must be a nonnegative integer") from exc
        if tag_batch_window_ms < 0:
            raise ValueError("TAG_BATCH_WINDOW_MS must be a nonnegative integer")

        return cls(
            device_id=device_id,
            device_api_key=device_api_key,
            api_base_url=api_base_url.rstrip("/"),
            reader_mode=reader_mode,
            http_timeout_seconds=number("HTTP_TIMEOUT_SECONDS", defaults.http_timeout_seconds),
            heartbeat_interval_seconds=number("HEARTBEAT_INTERVAL_SECONDS", defaults.heartbeat_interval_seconds),
            event_retry_interval_seconds=number("EVENT_RETRY_INTERVAL_SECONDS", defaults.event_retry_interval_seconds),
            tag_batch_window_ms=tag_batch_window_ms,
            tag_absence_reset_seconds=number("TAG_ABSENCE_RESET_SECONDS", defaults.tag_absence_reset_seconds, allow_zero=True),
            green_led_duration_seconds=number("GREEN_LED_DURATION_SECONDS", defaults.green_led_duration_seconds, allow_zero=True),
            red_led_duration_seconds=number("RED_LED_DURATION_SECONDS", defaults.red_led_duration_seconds, allow_zero=True),
            buzzer_duration_seconds=number("BUZZER_DURATION_SECONDS", defaults.buzzer_duration_seconds, allow_zero=True),
            short_blink_seconds=number("SHORT_BLINK_SECONDS", defaults.short_blink_seconds, allow_zero=True),
            event_queue_path=_local_path(setting("EVENT_QUEUE_PATH", defaults.event_queue_path)),
            log_path=_local_path(setting("LOG_PATH", defaults.log_path)),
            tls_ca_file=tls_ca_file,
            status_path=_local_path(setting("STATUS_PATH", defaults.status_path)),
        )
