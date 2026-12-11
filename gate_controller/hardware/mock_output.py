import time
from collections.abc import Callable
from gate_controller.config import Config
from gate_controller.hardware.base_output import BaseOutput


class MockOutput(BaseOutput):
    def __init__(self, config: Config, should_stop: Callable[[], bool] = lambda: False) -> None:
        self.config = config
        self.should_stop = should_stop

    def _wait(self, seconds: float) -> bool:
        deadline = time.monotonic() + seconds
        while not self.should_stop():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return False
            time.sleep(min(remaining, 0.1))
        return True

    def show_decision(self, decision: str) -> None:
        decision = decision.upper()
        if decision == "ALLOW":
            print("[GPIO] GREEN_LED ON")
            self._wait(self.config.green_led_duration_seconds)
            print("[GPIO] GREEN_LED OFF")
        elif decision == "DENY":
            print("[GPIO] RED_LED ON | BUZZER ON")
            self._wait(max(self.config.red_led_duration_seconds, self.config.buzzer_duration_seconds))
            print("[GPIO] RED_LED OFF | BUZZER OFF")
        elif decision == "REVIEW":
            for _ in range(2):
                print("[GPIO] RED_LED BLINK | BUZZER SHORT_BEEP")
                if self._wait(self.config.short_blink_seconds):
                    break
            print("[GPIO] LEDS OFF | BUZZER OFF")
        else:  # ERROR
            for _ in range(3):
                print("[GPIO] RED_LED BLINK")
                if self._wait(self.config.short_blink_seconds):
                    break
            print("[GPIO] LEDS OFF")

    def close(self) -> None:
        print("[GPIO] Outputs closed (IDLE)")
