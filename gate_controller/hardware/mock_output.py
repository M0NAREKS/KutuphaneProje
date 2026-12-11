import time
from gate_controller.config import Config
from gate_controller.hardware.base_output import BaseOutput


class MockOutput(BaseOutput):
    def __init__(self, config: Config) -> None:
        self.config = config

    def show_decision(self, decision: str) -> None:
        decision = decision.upper()
        if decision == "ALLOW":
            print("[GPIO] GREEN_LED ON")
            time.sleep(self.config.green_led_duration_seconds)
            print("[GPIO] GREEN_LED OFF")
        elif decision == "DENY":
            print("[GPIO] RED_LED ON | BUZZER ON")
            time.sleep(max(self.config.red_led_duration_seconds, self.config.buzzer_duration_seconds))
            print("[GPIO] RED_LED OFF | BUZZER OFF")
        elif decision == "REVIEW":
            for _ in range(2):
                print("[GPIO] RED_LED BLINK | BUZZER SHORT_BEEP")
                time.sleep(self.config.short_blink_seconds)
            print("[GPIO] LEDS OFF | BUZZER OFF")
        else:  # ERROR
            for _ in range(3):
                print("[GPIO] RED_LED BLINK")
                time.sleep(self.config.short_blink_seconds)
            print("[GPIO] LEDS OFF")

    def close(self) -> None:
        print("[GPIO] Outputs closed (IDLE)")