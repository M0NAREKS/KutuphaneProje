"""Çakışmayan, kesilebilir GPIO bildirimleri."""

import logging
import math
import re
import threading
import time
from collections.abc import Callable, Iterator, Mapping
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from typing import ContextManager, Protocol

from gate_controller.config import Config
from gate_controller.hardware.base_output import BaseOutput

logger = logging.getLogger(__name__)


class Pin(Protocol):
    def on(self) -> None: ...
    def off(self) -> None: ...
    def close(self) -> None: ...


@dataclass(frozen=True)
class OutputPin:
    number: int
    active_high: bool


@dataclass(frozen=True)
class GPIOSettings:
    green: OutputPin
    red: OutputPin
    buzzer: OutputPin
    cooldown: float = 1.0
    chip: int | None = None

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> "GPIOSettings":
        def pin(name: str) -> OutputPin:
            try:
                number = int(env[f"GPIO_{name}_PIN"])
                polarity = env[f"GPIO_{name}_ACTIVE_HIGH"].strip().lower()
            except (KeyError, ValueError):
                raise ValueError(f"Set GPIO_{name}_PIN and GPIO_{name}_ACTIVE_HIGH explicitly") from None
            if polarity not in ("true", "false"):
                raise ValueError(f"GPIO_{name}_ACTIVE_HIGH must be true or false")
            return OutputPin(number, polarity == "true")

        device = env.get("SMARTLIBRARY_GPIO_DEVICE", "")
        chip = re.fullmatch(r"/dev/gpiochip([0-9]+)", device)
        if device and chip is None:
            raise ValueError("SMARTLIBRARY_GPIO_DEVICE must identify a GPIO chip")
        return cls(pin("GREEN"), pin("RED"), pin("BUZZER"), float(env.get("GPIO_COOLDOWN_SECONDS", "1")),
                   int(chip.group(1)) if chip else None)

    def __post_init__(self) -> None:
        pins = (self.green, self.red, self.buzzer)
        if any(type(pin.number) is not int or not 0 <= pin.number <= 27 for pin in pins):
            raise ValueError("GPIO pins must be BCM numbers between 0 and 27")
        if len({pin.number for pin in pins}) != len(pins):
            raise ValueError("GPIO pins must be distinct")
        if not math.isfinite(self.cooldown) or self.cooldown < 0:
            raise ValueError("GPIO cooldown must be finite and nonnegative")


def _safe(operation: Callable[[], None], component: str) -> None:
    try:
        operation()
    except Exception as exc:
        logger.error("hardware=gpio state=cleanup_failed component=%s error=%s",
                     component, type(exc).__name__)


@contextmanager
def gpiozero_pins(settings: GPIOSettings, make_factory=None) -> Iterator[Mapping[str, Pin]]:
    from gpiozero import DigitalOutputDevice

    if make_factory is None:
        from gpiozero.pins.lgpio import LGPIOFactory
        factory = LGPIOFactory(chip=settings.chip)
    else:
        factory = make_factory()

    with ExitStack() as cleanup:
        cleanup.callback(_safe, factory.close, "factory")
        pins = {}
        for name in ("green", "red", "buzzer"):
            pin = getattr(settings, name)
            device = DigitalOutputDevice(pin.number, active_high=pin.active_high,
                                         initial_value=False, pin_factory=factory)
            cleanup.callback(_safe, device.close, name)
            cleanup.callback(_safe, device.off, name)
            pins[name] = device
        yield pins


class GPIOOutput(BaseOutput):
    """Tek iş parçacığı pinleri yönetir. Karar çağrıları donanımı beklemez."""

    def __init__(
        self,
        config: Config,
        settings: GPIOSettings,
        connect: Callable[[GPIOSettings], ContextManager[Mapping[str, Pin]]] = gpiozero_pins,
        notify: Callable[[str], None] = lambda _state: None,
    ) -> None:
        self.config = config
        self.settings = settings
        self._connect = connect
        self._notify = notify
        self._condition = threading.Condition()
        self._closed = False
        self._pending: str | None = None
        self._active: str | None = None
        self._ready_at = 0.0
        self._worker = threading.Thread(target=self._run, name="gate-gpio")
        self._worker.start()

    def show_decision(self, decision: str) -> None:
        if decision not in {"ALLOW", "DENY", "REVIEW", "ERROR"}:
            decision = "ERROR"
        with self._condition:
            if self._closed or time.monotonic() < self._ready_at:
                return
            if self._active not in (None, "ALLOW") or self._pending not in (None, "ALLOW"):
                return
            if self._active == "ALLOW" and decision == "ALLOW":
                return
            self._pending = decision
            self._condition.notify()

    def _take(self) -> str | None:
        with self._condition:
            self._condition.wait_for(lambda: self._closed or self._pending is not None)
            if self._closed:
                return None
            self._active, self._pending = self._pending, None
            return self._active

    def _interrupted(self, decision: str) -> bool:
        return self._closed or (decision == "ALLOW" and self._pending is not None)

    def _signal(self, pins: Mapping[str, Pin], decision: str) -> None:
        durations = {
            "ALLOW": {"green": self.config.green_led_duration_seconds},
            "DENY": {"red": self.config.red_led_duration_seconds, "buzzer": self.config.buzzer_duration_seconds},
            "REVIEW": {"red": self.config.short_blink_seconds, "buzzer": self.config.short_blink_seconds},
            "ERROR": {"red": self.config.red_led_duration_seconds},
        }[decision]
        active = {}
        try:
            for name, duration in durations.items():
                if duration > 0:
                    pins[name].on()
                    active[name] = time.monotonic() + duration
            for name, deadline in sorted(active.items(), key=lambda item: item[1]):
                with self._condition:
                    interrupted = self._condition.wait_for(
                        lambda: self._interrupted(decision), timeout=max(0, deadline - time.monotonic())
                    )
                if interrupted:
                    break
                pins[name].off()
                del active[name]
        finally:
            # Diğer çıkışlar da kapatılır, bir kapatma işlemi başarısız olsa bile.
            for name in active:
                _safe(pins[name].off, name)

    def _run(self) -> None:
        decision = None
        while True:
            try:
                with self._connect(self.settings) as pins:
                    logger.info("hardware=gpio state=ready")
                    self._notify("healthy")
                    while True:
                        if decision is None:
                            decision = self._take()
                        if decision is None:
                            return
                        with self._condition:
                            if self._interrupted(decision):
                                decision = None
                                continue
                        self._signal(pins, decision)
                        with self._condition:
                            if decision != "ALLOW":
                                self._ready_at = time.monotonic() + self.settings.cooldown
                            self._active = None
                        decision = None
            except Exception as exc:
                logger.error("hardware=gpio state=unavailable error=%s", type(exc).__name__)
                self._notify("unavailable")
                with self._condition:
                    self._ready_at = time.monotonic() + max(1.0, self.settings.cooldown)
                    self._active = self._pending = None
                # Arızadan önceki karar tekrar oynatılmaz. Yeni tarama bağlantıyı yeniden açar.
                decision = self._take()
                if decision is None:
                    return

    def close(self) -> None:
        with self._condition:
            self._closed = True
            self._condition.notify_all()
        self._worker.join()
        self._notify("disconnected")
        logger.info("hardware=gpio state=closed")
