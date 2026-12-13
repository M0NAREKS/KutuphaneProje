import json

from gate_controller import preflight


def test_mock_preflight_needs_neither_gpio_nor_backend(tmp_path):
    config = tmp_path / "gate.env"
    config.write_text("DEVICE_API_KEY=local-test-key\nAPI_BASE_URL=http://127.0.0.1:1\n")
    assert preflight.inspect(config) == {
        "configuration": "ready", "reader": "simulated", "gpio": "simulated",
    }


def test_real_preflight_reports_missing_reader_without_opening_devices(tmp_path, monkeypatch):
    config = tmp_path / "gate.env"
    config.write_text(
        "DEVICE_API_KEY=local-test-key\nAPI_BASE_URL=http://127.0.0.1:1\n"
        "READER_MODE=REAL\nRFID_TRANSPORT=hid\nRFID_PARSER=hex-report\n"
        "RFID_USB_DEVICE=7-9\nRFID_USB_INTERFACE=1.0\nRFID_USB_VID_PID=1234:abcd\n"
    )
    monkeypatch.setattr(preflight, "find_reader_node", lambda *args: (_ for _ in ()).throw(OSError()))
    assert preflight.inspect(config)["reader"] == "disconnected"


def test_invalid_preflight_reports_no_secrets(tmp_path, monkeypatch, capsys):
    config = tmp_path / "gate.env"
    config.write_text("DEVICE_API_KEY=sensitive-test-value\nAPI_BASE_URL=http://192.0.2.1:8000\n")
    monkeypatch.setattr("sys.argv", ["preflight", "--env-file", str(config)])
    assert preflight.main() == 2
    output = capsys.readouterr().out
    assert json.loads(output) == {"configuration": "invalid", "state": "unavailable"}
    assert "sensitive-test-value" not in output
