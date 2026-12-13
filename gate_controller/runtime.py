"""Çalışma zamanının ve ön kontrolün ortak yapılandırma seçimi."""

from collections.abc import Callable
from pathlib import Path

from gate_controller.config import Config, read_environment
from gate_controller.hardware.gpio_output import GPIOSettings
from gate_controller.readers.base_reader import BaseReader
from gate_controller.readers.idle_reader import IdleReader
from gate_controller.readers.mock_reader import MockReader
from gate_controller.readers.usb_transport import build_usb_reader


def load_runtime(
    path: Path, *, mode: str | None = None, service: bool = False,
    notify_reader: Callable[[str], None] = lambda _state: None,
) -> tuple[Config, str, GPIOSettings | None, BaseReader]:
    config = Config.from_env(path, mode=mode)
    env = read_environment(path)
    output_mode = env.get("OUTPUT_MODE", "mock").strip().lower()
    if output_mode not in {"mock", "gpio"}:
        raise ValueError("OUTPUT_MODE must be MOCK or GPIO")
    gpio = GPIOSettings.from_env(env) if output_mode == "gpio" else None
    if config.reader_mode == "REAL":
        reader = build_usb_reader(env, notify=notify_reader)
    else:
        reader = IdleReader() if service else MockReader()
    return config, output_mode, gpio, reader
