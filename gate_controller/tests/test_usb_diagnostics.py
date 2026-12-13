"""Gerçek USB donanımı gerektirmeyen keşif ve yakalama regresyonları."""

import json
import os
from contextlib import contextmanager
from pathlib import Path

import pytest

from gate_controller import usb_diagnostics as usb


def _attributes(path, **values):
    path.mkdir(parents=True, exist_ok=True)
    for name, value in values.items():
        (path / name).write_text(value + "\n")
    return path


@pytest.fixture
def usb_tree(tmp_path, monkeypatch):
    sysfs = tmp_path / "sys"
    bus = _attributes(sysfs / "bus/usb/devices")
    device = _attributes(sysfs / "devices/controller/1-4", idVendor="1234", idProduct="abcd",
                         busnum="1", devnum="7", product="Test device")
    bus.joinpath("1-4").symlink_to(device, target_is_directory=True)
    for suffix, cls, kind, name in [
        ("0", "ff", "tty", "ttyUSB2"),
        ("1", "03", "hidraw", "hidraw1"),
        ("2", "ff", None, None),
    ]:
        interface = _attributes(device / f"1-4:1.{suffix}", bInterfaceClass=cls,
                                bInterfaceSubClass="00", bInterfaceProtocol="00")
        bus.joinpath(interface.name).symlink_to(interface, target_is_directory=True)
        _attributes(interface / "ep_81", bEndpointAddress="81", direction="in",
                    type="Interrupt", wMaxPacketSize="0040")
        if kind:
            driver = _attributes(sysfs / "bus/usb/drivers" / kind)
            interface.joinpath("driver").symlink_to(driver, target_is_directory=True)
            node = _attributes(interface / "nested" / name, dev="1:2")
            _attributes(sysfs / "class" / kind).joinpath(name).symlink_to(node, target_is_directory=True)
    unrelated = _attributes(sysfs / "devices/virtual/tty/tty0", dev="1:3")
    sysfs.joinpath("class/tty/tty0").symlink_to(unrelated, target_is_directory=True)
    monkeypatch.setattr(usb, "SYSFS", sysfs)
    return device


def test_discovery_reports_driver_interfaces_and_scoped_nodes(usb_tree, capsys):
    assert usb.main(["discover"]) == 0
    device, = json.loads(capsys.readouterr().out)
    assert (device["vid"], device["pid"], device["bus"], device["address"]) == ("1234", "abcd", 1, 7)
    tty, hid, other = device["interfaces"]
    assert tty["nodes"] == [{"kind": "tty", "node": "/dev/ttyUSB2", "major_minor": "1:2"}]
    assert hid["class_hint"] == "hid"
    assert hid["driver"] == "hidraw"
    assert hid["nodes"][0]["node"] == "/dev/hidraw1"
    assert other["class_hint"] == "vendor-specific"
    assert other["nodes"] == []
    assert other["endpoints"][0]["direction"] == "in"


@pytest.mark.parametrize("node", ["/dev/hidraw99", "/dev/ttyUSB2"])
def test_capture_refuses_unrelated_and_serial_nodes(usb_tree, capsys, node):
    assert usb.main(["capture", "--device", "1-4", "--node", node]) == 1
    assert "exact hidraw" in capsys.readouterr().err


def test_reads_preserve_partial_and_duplicate_chunks_across_separate_connections():
    for _ in range(2):
        read, write = os.pipe()
        try:
            chunks = usb.read_chunks(read, 1)
            for value in (b"\x00E", b"PC\xff", b"PC\xff"):
                os.write(write, value)
                assert next(chunks) == value
            os.close(write)
            write = None
            with pytest.raises(usb.Disconnected):
                next(chunks)
        finally:
            os.close(read)
            if write is not None:
                os.close(write)


def test_capture_records_disconnect_and_a_fresh_capture_can_recover(usb_tree, monkeypatch, capsys):
    def fake_chunks(fd, seconds):
        yield b"\x00\xff"
        raise usb.Disconnected

    @contextmanager
    def source(path: Path, major_minor):
        assert path == Path("/dev/hidraw1")
        assert major_minor == "1:2"
        yield 123

    monkeypatch.setattr(usb, "open_read_only", source)
    monkeypatch.setattr(usb, "read_chunks", fake_chunks)
    args = ["capture", "--device", "1-4", "--node", "/dev/hidraw1"]
    assert usb.main(args) == 2
    records = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert records[1]["hex"] == "00ff"
    assert records[-1] == {"type": "end", "reason": "disconnected", "records": 1}
    assert usb.main([*args, "--limit", "1"]) == 0
    records = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert records[-1] == {"type": "end", "reason": "limit", "records": 1}


def test_usbmon_filters_and_preserves_identical_records_and_truncation():
    incoming = b"abcd 10 C Ii:1:007:1 0:8 6 = 0001 ff\n"
    traffic = [
        b"garbage\n",
        b"x 11 C Ii:1:008:1 0:8 2 = ffff\n",
        b"x 12 C Bo:1:007:2 0 2 = ffff\n",
        b"x 13 S Ii:1:007:1 0:8 2 = ffff\n",
        b"x 14 C Bi:1:007:1 -32 2 = ffff\n",
        b"x 15 C Bi:1:007:1 0 2 = 00zz\n",
        b"x 16 C Bi:1:007:1 0 2 = 001\n",
        b"x 17 C Bi:1:007:1 0 2 =\n",
        incoming[:17], incoming[17:], incoming,
        b"x 18 C Bi:1:007:2 0 1 = ff\n",
        b"x 19 C Ci:1:007:0 0 1 = ab\n",
        incoming[:-1],
    ]
    expected = {"hex": "0001ff", "reported_length": 6, "endpoint": 1, "transfer": "Ii", "truncated": True}
    assert list(usb.usbmon_records(traffic, 1, 7)) == [
        expected, expected, {"hex": "ff", "reported_length": 1, "endpoint": 2, "transfer": "Bi", "truncated": False},
        {"hex": "ab", "reported_length": 1, "endpoint": 0, "transfer": "Ci", "truncated": False},
    ]


def test_usbmon_discards_oversized_line_and_recovers_at_next_delimiter():
    valid = b"x 18 C Bi:1:007:2 0 1 = ff\n"
    payload = [b"a" * usb.MAX_MON_LINE, b"more\n" + valid]
    assert list(usb.usbmon_records(payload, 1, 7)) == [
        {"hex": "ff", "reported_length": 1, "endpoint": 2, "transfer": "Bi", "truncated": False},
    ]


@pytest.mark.parametrize("option,value", [("--seconds", "nan"), ("--seconds", "121"), ("--limit", "0")])
def test_capture_limits(option, value):
    with pytest.raises(SystemExit) as exc:
        usb.main(["capture-usbmon", "--device", "1-4", option, value])
    assert exc.value.code == 2
