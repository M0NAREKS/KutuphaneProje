"""Pi kurulumunun sistem servisi ve fiziksel GPIO gerektirmeyen testleri."""

import argparse
import importlib.util
from pathlib import Path
from unittest.mock import Mock

import pytest

SOURCE = Path(__file__).resolve().with_name("install.py")
SPEC = importlib.util.spec_from_file_location("pi_install", SOURCE)
installer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(installer)


@pytest.fixture
def deployment(tmp_path, monkeypatch):
    source = tmp_path / "source/gate_controller"
    source.mkdir(parents=True)
    for name, content in {
        "main.py": "# old\n",
        ".env.example": "DEVICE_API_KEY=replace_with_local_key\n",
        "requirements.txt": "",
        ".env": "forbidden",
        "events.db": "forbidden",
    }.items():
        (source / name).write_text(content)
    monkeypatch.setattr(installer, "SOURCE", source)
    system = Mock()
    monkeypatch.setattr(installer, "run", system)
    args = argparse.Namespace(stage=tmp_path / "root", activate=False, config=None, hardware=False,
                              reader_device=None, gpio_device=None)
    return source, system, args


def test_install_repeat_and_upgrade_preserve_config_queue_and_old_release(deployment):
    source, system, args = deployment
    installer.install(args)
    base = args.stage / "opt/smartlibrary-gate"
    first = (base / "current").resolve()
    config = args.stage / "etc/smartlibrary-gate/gate.env"
    queue = args.stage / "var/lib/smartlibrary-gate/events.db"
    config.write_text("preserve this configuration")
    queue.write_bytes(b"preserve this SQLite queue")
    assert not (first / "gate_controller/.env").exists()
    assert not (first / "gate_controller/events.db").exists()
    first_calls = system.call_count
    installer.install(args)
    assert system.call_count == first_calls
    assert (base / "current").resolve() == first
    (source / "main.py").write_text("# upgrade\n")
    installer.install(args)
    assert system.call_count > first_calls
    assert (base / "current").resolve() != first
    assert (first / "gate_controller/main.py").read_text() == "# old\n"
    assert config.read_text() == "preserve this configuration"
    assert queue.read_bytes() == b"preserve this SQLite queue"
    assert not (args.stage / "etc/systemd/system/smartlibrary-gate.service.d").exists()


def test_failed_dependency_upgrade_retains_active_release(deployment):
    source, system, args = deployment
    installer.install(args)
    link = args.stage / "opt/smartlibrary-gate/current"
    original = link.resolve()
    (source / "main.py").write_text("# candidate\n")
    system.side_effect = OSError("simulated dependency failure")
    with pytest.raises(OSError):
        installer.install(args)
    assert link.resolve() == original
    assert list((link.parent / "releases").iterdir()) == [original]


def test_device_permissions_require_explicit_named_hardware_and_matching_config(deployment, monkeypatch):
    _, _, args = deployment
    args.hardware = True
    args.reader_device = "/dev/hidraw3"
    args.gpio_device = "/dev/gpiochip0"
    monkeypatch.setattr(installer, "policy_configuration", lambda release, config: {
        "READER_MODE": "REAL", "OUTPUT_MODE": "GPIO", "RFID_TRANSPORT": "hid",
        "RFID_USB_DEVICE": "1-4", "RFID_USB_VID_PID": "1234:5678",
    })
    installer.install(args)
    overrides = (args.stage / "etc/systemd/system/smartlibrary-gate.service.d/60-hardware.conf").read_text()
    rules = (args.stage / "etc/udev/rules.d/90-smartlibrary-gate.rules").read_text()
    assert "DeviceAllow=/dev/hidraw3 r\n" in overrides
    assert "DeviceAllow=/dev/gpiochip0 rw\n" in overrides
    assert 'ATTRS{idVendor}=="1234"' in rules
    assert 'KERNELS=="1-4"' in rules
    assert "char-" not in overrides
    args.reader_device = "/dev/hidraw*"
    with pytest.raises(ValueError, match="explicit"):
        installer.install(args)


def test_stage_never_activates_systemd(deployment):
    _, system, args = deployment
    args.activate = True
    with pytest.raises(ValueError, match="cannot activate"):
        installer.install(args)
    system.assert_not_called()


def test_failed_live_restart_restores_prior_release(tmp_path, monkeypatch):
    previous = tmp_path / "old"
    candidate = tmp_path / "new"
    previous.mkdir()
    candidate.mkdir()
    link = tmp_path / "current"
    link.symlink_to(previous.relative_to(tmp_path))
    monkeypatch.setattr(installer.subprocess, "run", Mock(return_value=argparse.Namespace(returncode=0)))
    roots = []

    def restart_trace(*command):
        if command[1] == "restart":
            roots.append(link.resolve())
            if link.resolve() == candidate:
                raise OSError("simulated activation failure")

    monkeypatch.setattr(installer, "run", restart_trace)
    with pytest.raises(OSError):
        installer.switch_release(tmp_path, candidate, live=True, activate=True)
    assert link.resolve() == previous
    assert roots == [candidate, previous]


def test_switching_to_mock_clears_previous_device_grants(deployment, monkeypatch):
    _, _, args = deployment
    args.hardware = True
    args.reader_device = "/dev/hidraw3"
    settings = {"READER_MODE": "REAL", "OUTPUT_MODE": "MOCK", "RFID_TRANSPORT": "hid",
                "RFID_USB_DEVICE": "1-4", "RFID_USB_VID_PID": "1234:5678"}
    monkeypatch.setattr(installer, "policy_configuration", lambda release, config: settings)
    installer.install(args)
    settings.update(READER_MODE="MOCK", OUTPUT_MODE="MOCK")
    args.hardware = False
    args.reader_device = None
    installer.install(args)
    overrides = args.stage / "etc/systemd/system/smartlibrary-gate.service.d/60-hardware.conf"
    rules = args.stage / "etc/udev/rules.d/90-smartlibrary-gate.rules"
    assert "DeviceAllow=" not in overrides.read_text()
    assert "RUN+=" not in rules.read_text()
