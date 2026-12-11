import math
import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import dotenv_values

GATE_DIR = Path(__file__).resolve().parent
DEFAULT_ENV_FILE = GATE_DIR / ".env"
DEFAULT_QUEUE_PATH = GATE_DIR / "storage" / "events.db"
DEFAULT_LOG_PATH = GATE_DIR / "logs" / "gate_controller.log"


def _local_path(value: str) -> Path:
    path = Path(value).expanduser()
    return path if path.is_absolute() else GATE_DIR / path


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

    @classmethod
    def from_env(cls, env_file: Path = DEFAULT_ENV_FILE, *, mode: str | None = None) -> "Config":
        defaults = cls()
        values = {key: value for key, value in dotenv_values(env_file).items() if value is not None}
        values.update(os.environ)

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

        api_base_url = setting("API_BASE_URL", defaults.api_base_url).rstrip("/")
        url = urlsplit(api_base_url)
        if url.scheme not in {"http", "https"} or not url.hostname or url.username or url.password:
            raise ValueError("API_BASE_URL must be an HTTP(S) URL without credentials")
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
            device_id=setting("DEVICE_ID", defaults.device_id),
            device_api_key=setting("DEVICE_API_KEY", defaults.device_api_key),
            api_base_url=api_base_url,
            reader_mode=reader_mode,
            http_timeout_seconds=number("HTTP_TIMEOUT_SECONDS", defaults.http_timeout_seconds),
            heartbeat_interval_seconds=number("HEARTBEAT_INTERVAL_SECONDS", defaults.heartbeat_interval_seconds),
            event_retry_interval_seconds=number("EVENT_RETRY_INTERVAL_SECONDS", defaults.event_retry_interval_seconds),
            tag_batch_window_ms=tag_batch_window_ms,
            tag_absence_reset_seconds=number("TAG_ABSENCE_RESET_SECONDS", defaults.tag_absence_reset_seconds, allow_zero=True),
            green_led_duration_seconds=number("GREEN_LED_DURATION_SECONDS", defaults.green_led_duration_seconds, allow_zero=True),
            red_led_duration_seconds=number("RED_LED_DURATION_SECONDS", defaults.red_led_duration_seconds, allow_zero=True),
            buzzer_duration_seconds=number("BUZZER_DURATION_SECONDS", defaults.buzzer_duration_seconds, allow_zero=True),
            event_queue_path=_local_path(setting("EVENT_QUEUE_PATH", defaults.event_queue_path)),
            log_path=_local_path(setting("LOG_PATH", defaults.log_path)),
        )
