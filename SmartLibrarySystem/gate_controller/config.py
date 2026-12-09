import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Config:
    device_id: str = os.getenv("DEVICE_ID", "GATE_01")
    device_api_key: str = os.getenv("DEVICE_API_KEY", "replace_with_local_key")
    api_base_url: str = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
    reader_mode: str = os.getenv("READER_MODE", "MOCK").upper()
    http_timeout_seconds: float = float(os.getenv("HTTP_TIMEOUT_SECONDS", "2"))
    heartbeat_interval_seconds: float = float(os.getenv("HEARTBEAT_INTERVAL_SECONDS", "10"))
    event_retry_interval_seconds: float = float(os.getenv("EVENT_RETRY_INTERVAL_SECONDS", "5"))
    tag_batch_window_ms: int = int(os.getenv("TAG_BATCH_WINDOW_MS", "500"))
    tag_absence_reset_seconds: float = float(os.getenv("TAG_ABSENCE_RESET_SECONDS", "2"))
    green_led_duration_seconds: float = float(os.getenv("GREEN_LED_DURATION_SECONDS", "2"))
    red_led_duration_seconds: float = float(os.getenv("RED_LED_DURATION_SECONDS", "3"))
    buzzer_duration_seconds: float = float(os.getenv("BUZZER_DURATION_SECONDS", "3"))
    short_blink_seconds: float = 0.2