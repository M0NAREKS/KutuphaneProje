from contextlib import contextmanager
from threading import Event
from time import monotonic
from unittest.mock import Mock

import pytest
from gpiozero.pins.mock import MockFactory

from gate_controller.config import Config
from gate_controller.hardware.gpio_output import GPIOOutput, GPIOSettings, OutputPin, gpiozero_pins
from gate_controller.services.api_client import ApiUnavailableError, InvalidResponseError
from gate_controller.tests.test_contract_flow import build

SETTINGS = GPIOSettings(OutputPin(17, True), OutputPin(22, False), OutputPin(23, True), 0.1)


class FakePin:
    def __init__(self, fail=False):
        self.active = False
        self.enabled = Event()
        self.disabled = Event()
        self.count = 0
        self.off_at = None
        self.fail = fail

    def on(self):
        if self.fail:
            raise OSError
        self.active = True
        self.count += 1
        self.enabled.set()

    def off(self):
        self.active = False
        self.off_at = monotonic()
        self.disabled.set()


def source(fail=None):
    pins = {name: FakePin(fail == name) for name in ("green", "red", "buzzer")}

    @contextmanager
    def connect(_settings):
        try:
            yield pins
        finally:
            for pin in pins.values():
                pin.off()

    return pins, connect


@pytest.mark.parametrize(("decision", "expected"), [
    ("ALLOW", {"green"}),
    ("DENY", {"red", "buzzer"}),
    ("REVIEW", {"red", "buzzer"}),
    ("ERROR", {"red"}),
    ("UNRECOGNIZED", {"red"}),
])
def test_all_decisions_and_shutdown(decision, expected):
    pins, connect = source()
    output = GPIOOutput(Config(short_blink_seconds=2), SETTINGS, connect)
    try:
        output.show_decision(decision)
        for name in expected:
            assert pins[name].enabled.wait(1)
        assert {name for name, pin in pins.items() if pin.active} == expected
    finally:
        output.close()
    assert not any(pin.active for pin in pins.values())
    assert not output._worker.is_alive()
    output.show_decision("ALLOW")
    assert pins["green"].count == int("green" in expected)


def test_gpiozero_sets_active_high_and_active_low_pins_inactive_on_open_and_close():
    factory = MockFactory()
    with gpiozero_pins(SETTINGS, lambda: factory) as pins:
        assert factory.pin(SETTINGS.green.number).state == 0
        assert factory.pin(SETTINGS.red.number).state == 1
        pins["red"].on()
        assert factory.pin(SETTINGS.red.number).state == 0
        pins["red"].off()
        assert factory.pin(SETTINGS.red.number).state == 1


def test_warning_interrupts_green_and_prevents_overlap_and_repeats():
    pins, connect = source()
    output = GPIOOutput(Config(green_led_duration_seconds=20, red_led_duration_seconds=20,
                              buzzer_duration_seconds=20), SETTINGS, connect)
    try:
        output.show_decision("ALLOW")
        assert pins["green"].enabled.wait(1)
        output.show_decision("DENY")
        assert pins["red"].enabled.wait(1)
        assert pins["green"].disabled.is_set()
        assert not pins["green"].active
        for _ in range(5):
            output.show_decision("DENY")
            output.show_decision("ALLOW")
        assert pins["green"].count == pins["red"].count == 1
    finally:
        start = monotonic()
        output.close()
        assert monotonic() - start < 1


def test_buzzer_and_red_durations_are_independent_and_cooldown_suppresses_new_alarm():
    pins, connect = source()
    output = GPIOOutput(Config(red_led_duration_seconds=0.2, buzzer_duration_seconds=0.03),
                        GPIOSettings(SETTINGS.green, SETTINGS.red, SETTINGS.buzzer, cooldown=5), connect)
    try:
        output.show_decision("DENY")
        assert pins["buzzer"].disabled.wait(1)
        assert pins["red"].disabled.wait(1)
        assert pins["buzzer"].off_at < pins["red"].off_at
        pins["red"].enabled.clear()
        output.show_decision("DENY")
        assert not pins["red"].enabled.wait(0.1)
        assert pins["red"].count == pins["buzzer"].count == 1
    finally:
        output.close()


def test_gpio_failure_releases_partial_alarm_and_accepts_fresh_signal_after_recovery(caplog):
    failed, fail = source(fail="buzzer")
    recovered, ready = source()
    released = Event()
    attempts = []

    @contextmanager
    def connect(settings):
        attempts.append(settings)
        if len(attempts) > 1:
            with ready(settings) as pins:
                yield pins
        else:
            try:
                with fail(settings) as pins:
                    yield pins
            finally:
                released.set()

    output = GPIOOutput(Config(), SETTINGS, connect)
    try:
        output.show_decision("DENY")
        assert released.wait(1)
        assert not failed["red"].active
        assert not recovered["red"].active
        deadline = monotonic() + 2
        while monotonic() < deadline and not recovered["green"].enabled.is_set():
            output.show_decision("ALLOW")
            recovered["green"].enabled.wait(0.03)
        assert recovered["green"].enabled.is_set()
        assert len(attempts) == 2
        assert "hardware=gpio state=unavailable" in caplog.text
    finally:
        output.close()


@pytest.mark.parametrize("failure", [ApiUnavailableError, InvalidResponseError])
def test_gate_api_fault_cannot_activate_green(tmp_path, failure):
    service, _, _, queue = build(tmp_path)
    service.api_client = Mock()
    service.api_client.verify_tags.side_effect = failure()
    pins, connect = source()
    output = GPIOOutput(Config(), SETTINGS, connect)
    service.output = output
    try:
        assert service.process_tags(["ABCD"]) == "ERROR"
        assert pins["red"].enabled.wait(1)
        assert not pins["green"].enabled.is_set()
        if failure is ApiUnavailableError:
            assert queue.get_pending_events()[0]["reason"] == "API_UNAVAILABLE"
    finally:
        output.close()


def test_pin_configuration_requires_values_and_rejects_duplicates():
    with pytest.raises(ValueError, match="GREEN_PIN"):
        GPIOSettings.from_env({})
    with pytest.raises(ValueError, match="distinct"):
        GPIOSettings(SETTINGS.green, SETTINGS.green, SETTINGS.buzzer)
