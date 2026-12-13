"""Pi USB taşıması. Protokol komutu göndermeden veri okur."""

import os
import select
from collections.abc import Callable, Mapping
from contextlib import AbstractContextManager
from pathlib import Path

from gate_controller.readers.transport_reader import HexLineParser, HexReportParser, TransportReader
from gate_controller.usb_diagnostics import discover, open_read_only


class HIDTransport:
    def __init__(self, source: AbstractContextManager[int]) -> None:
        self._source = source
        self._fd = source.__enter__()
        try:
            self._poll = select.poll()
            self._poll.register(self._fd, select.POLLIN)
        except BaseException:
            self.close()
            raise

    def read(self, timeout: float) -> bytes | None:
        events = self._poll.poll(timeout * 1000)
        if not events:
            return None
        if events[0][1] & select.POLLIN:
            try:
                data = os.read(self._fd, 4096)
            except BlockingIOError:
                return None
            if data:
                return data
        raise OSError("HID device disconnected")

    def close(self) -> None:
        self._source.__exit__(None, None, None)


class SerialTransport:
    def __init__(self, path: Path, major_minor: str, options: dict) -> None:
        from serial import Serial

        port = Serial(port=None, exclusive=True, **options)
        try:
            port.port = str(path)
            port.dtr = False
            port.rts = False
            port.open()
            metadata = os.fstat(port.fileno())
            if f"{os.major(metadata.st_rdev)}:{os.minor(metadata.st_rdev)}" != major_minor:
                raise OSError("Serial device changed")
            self._port = port
        except BaseException:
            port.close()
            raise

    def read(self, timeout: float) -> bytes | None:
        self._port.timeout = timeout
        first = self._port.read(1)
        if not first:
            return None
        self._port.timeout = 0
        return first + self._port.read(min(self._port.in_waiting, 4095))

    def close(self) -> None:
        self._port.close()


def _serial_options(env: Mapping[str, str]) -> dict:
    try:
        baud = int(env["RFID_SERIAL_BAUD"])
        bits = int(env["RFID_SERIAL_BITS"])
        parity = env["RFID_SERIAL_PARITY"].strip().upper()
        stop = float(env["RFID_SERIAL_STOP_BITS"])
        flow = env["RFID_SERIAL_FLOW"].strip().lower()
    except (KeyError, ValueError):
        raise ValueError("Set documented RFID_SERIAL_BAUD, BITS, PARITY, STOP_BITS and FLOW values") from None
    if baud <= 0 or bits not in (5, 6, 7, 8) or parity not in ("N", "E", "O", "M", "S") or (
        stop not in (1, 1.5, 2) or flow not in ("none", "xonxoff", "rtscts", "dsrdtr")
    ):
        raise ValueError("Invalid RFID serial settings")
    return dict(baudrate=baud, bytesize=bits, parity=parity, stopbits=stop,
                xonxoff=flow == "xonxoff", rtscts=flow == "rtscts", dsrdtr=flow == "dsrdtr")


def find_reader_node(usb_device: str, interface: str, identity: str, kind: str) -> dict:
    nodes = [
        node
        for device in discover()
        if device["device"] == usb_device and f"{device['vid']}:{device['pid']}" == identity
        for entry in device["interfaces"] if entry["interface"] == f"{usb_device}:{interface}"
        for node in entry["nodes"] if node["kind"] == kind
    ]
    if len(nodes) != 1:
        raise OSError("Configured USB interface missing or ambiguous")
    return nodes[0]


def build_usb_reader(env: Mapping[str, str], notify: Callable[[str], None] = lambda _state: None) -> TransportReader:
    import re

    transport = env.get("RFID_TRANSPORT", "").strip().lower()
    mode = env.get("RFID_PARSER", "").strip().lower()
    profiles = {
        ("serial", "hex-lines"): ("tty", HexLineParser),
        ("hid", "hex-report"): ("hidraw", HexReportParser),
    }
    if (transport, mode) not in profiles:
        raise ValueError("REAL requires an explicit matching RFID_TRANSPORT and RFID_PARSER profile")
    usb_device = env.get("RFID_USB_DEVICE", "").strip()
    interface = env.get("RFID_USB_INTERFACE", "").strip()
    identity = env.get("RFID_USB_VID_PID", "").strip().lower()
    if not re.fullmatch(r"[0-9]+-[0-9]+(?:\.[0-9]+)*", usb_device) or not re.fullmatch(
        r"[0-9]+\.[0-9]+", interface
    ) or not re.fullmatch(r"[0-9a-f]{4}:[0-9a-f]{4}", identity):
        raise ValueError("Set RFID_USB_DEVICE, RFID_USB_INTERFACE and RFID_USB_VID_PID from USB discovery")

    kind, parser = profiles[transport, mode]
    options = _serial_options(env) if transport == "serial" else {}

    def connect():
        node = find_reader_node(usb_device, interface, identity, kind)
        path = Path(node["node"])
        if transport == "serial":
            return SerialTransport(path, node["major_minor"], options)
        return HIDTransport(open_read_only(path, node["major_minor"]))

    return TransportReader(connect, parser(), notify=notify)
