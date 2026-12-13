"""Raspberry Pi OS üzerinde USB keşfi ve seçili aygıttan salt okunur veri yakalama."""

import argparse
import errno
import json
import math
import os
import re
import select
import stat
import sys
import time
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from pathlib import Path

SYSFS = Path("/sys")
DEV = Path("/dev")
READ_SIZE = 4096
MAX_MON_LINE = 4096
USB_CLASSES = {"02": "cdc-control", "03": "hid", "0a": "cdc-data", "ff": "vendor-specific"}
HEX = re.compile(rb"[0-9a-fA-F]+")


def _text(path: Path) -> str | None:
    try:
        return path.read_text(errors="replace").strip()
    except FileNotFoundError:
        return None


def _nodes(sysfs: Path, dev: Path) -> Iterator[tuple[Path, dict]]:
    for kind in ("tty", "hidraw", "input"):
        for entry in sorted((sysfs / "class" / kind).glob("*")):
            if kind == "input" and not re.fullmatch(r"event[0-9]+", entry.name):
                continue
            number = _text(entry / "dev")
            if number:
                node = dev / entry.name if kind != "input" else dev / "input" / entry.name
                yield entry.resolve(), {"kind": kind, "node": str(node), "major_minor": number}


def discover(sysfs: Path = SYSFS, dev: Path = DEV) -> list[dict]:
    """USB tanımlayıcılarını ve sürücü düğümlerini sysfs üzerinden eşleştirir."""
    devices = sorted((sysfs / "bus/usb/devices").glob("*"))
    nodes = list(_nodes(sysfs, dev))
    result = []
    for device in devices:
        vendor, product = _text(device / "idVendor"), _text(device / "idProduct")
        bus, address = _text(device / "busnum"), _text(device / "devnum")
        if not (vendor and product and bus and address):
            continue
        interfaces = []
        for interface in devices:
            if not interface.name.startswith(device.name + ":"):
                continue
            resolved = interface.resolve()
            cls = _text(interface / "bInterfaceClass")
            endpoints = [
                {key: _text(endpoint / key) for key in ("bEndpointAddress", "type", "direction", "wMaxPacketSize")}
                for endpoint in sorted(interface.glob("ep_*"))
            ]
            driver = interface / "driver"
            interfaces.append({
                "interface": interface.name, "class": cls, "class_hint": USB_CLASSES.get(cls, "other"),
                "subclass": _text(interface / "bInterfaceSubClass"),
                "protocol": _text(interface / "bInterfaceProtocol"),
                "driver": driver.resolve().name if driver.is_symlink() else None,
                "endpoints": endpoints,
                "nodes": [data for path, data in nodes if path.is_relative_to(resolved)],
            })
        result.append({
            "device": device.name, "vid": vendor, "pid": product, "bus": int(bus), "address": int(address),
            "manufacturer": _text(device / "manufacturer"), "product": _text(device / "product"),
            "interfaces": interfaces,
        })
    return result


class Disconnected(Exception):
    """Yakalama kaynağı kapandı veya aygıt ayrıldı."""


@contextmanager
def open_read_only(path: Path, major_minor: str | None = None):
    flags = os.O_RDONLY | os.O_NONBLOCK | os.O_NOCTTY | os.O_NOFOLLOW
    fd = os.open(path, flags)
    try:
        if major_minor is not None:
            meta = os.fstat(fd)
            if not stat.S_ISCHR(meta.st_mode) or f"{os.major(meta.st_rdev)}:{os.minor(meta.st_rdev)}" != major_minor:
                raise ValueError("Device node no longer matches sysfs. Discover the reader again.")
        yield fd
    finally:
        os.close(fd)


def read_chunks(fd: int, seconds: float) -> Iterator[bytes]:
    """Okuma parçalarını olduğu gibi verir; bağlantı sonunu açıkça bildirir."""
    deadline = time.monotonic() + seconds
    poll = select.poll()
    poll.register(fd, select.POLLIN)
    while (remaining := deadline - time.monotonic()) > 0:
        events = poll.poll(math.ceil(remaining * 1000))
        if not events:
            continue
        _, mask = events[0]
        if not mask & select.POLLIN:
            raise Disconnected
        try:
            chunk = os.read(fd, READ_SIZE)
        except BlockingIOError:
            continue
        except OSError as exc:
            if exc.errno in {errno.EIO, errno.ENODEV, errno.ENXIO}:
                raise Disconnected from exc
            raise
        if not chunk:
            raise Disconnected
        yield chunk


def usbmon_records(chunks: Iterable[bytes], bus: int, address: int) -> Iterator[dict]:
    """usbmon 1u biçiminden seçilen aygıtın başarılı USB IN verisini çıkarır."""
    partial = bytearray()
    discarding = False
    for chunk in chunks:
        pieces = chunk.split(b"\n")
        for index, piece in enumerate(pieces):
            complete = index < len(pieces) - 1
            if not discarding:
                if len(partial) + len(piece) <= MAX_MON_LINE:
                    partial.extend(piece)
                    if complete:
                        record = _usbmon_line(bytes(partial), bus, address)
                        if record:
                            yield record
                else:
                    discarding = True
            if complete:
                partial.clear()
                discarding = False


def _usbmon_line(line: bytes, bus: int, address: int) -> dict | None:
    fields = line.split()
    if len(fields) < 8 or fields[2] != b"C" or fields[6] != b"=":
        return None
    pipe = fields[3].split(b":")
    if len(pipe) != 4 or pipe[0] not in {b"Bi", b"Ii", b"Ci"}:
        return None
    payload = b"".join(fields[7:])
    if not HEX.fullmatch(payload) or len(payload) % 2:
        return None
    try:
        reported = int(fields[5])
        endpoint = int(pipe[3])
        if (
            (int(pipe[1]), int(pipe[2])) != (bus, address)
            or int(fields[4].split(b":", 1)[0]) != 0
            or (endpoint != 0 if pipe[0] == b"Ci" else not 1 <= endpoint <= 15)
            or reported < len(payload) // 2
        ):
            return None
    except ValueError:
        return None
    return {"hex": payload.decode("ascii").lower(), "reported_length": reported, "endpoint": endpoint,
            "transfer": pipe[0].decode("ascii"),
            "truncated": len(payload) // 2 < reported}


def _bounded_seconds(value: str) -> float:
    seconds = float(value)
    if not 0 < seconds <= 120:
        raise argparse.ArgumentTypeError("Duration must be greater than 0 and at most 120 seconds.")
    return seconds


def _record_limit(value: str) -> int:
    limit = int(value)
    if not 1 <= limit <= 10000:
        raise argparse.ArgumentTypeError("Record limit must be between 1 and 10000.")
    return limit


def _emit(record: dict) -> None:
    print(json.dumps(record), flush=True)


def capture(args: argparse.Namespace, device: dict) -> int:
    path = SYSFS / "bus/usb/devices" / device["device"]
    original_inode = path.stat().st_ino
    source = args.node
    major_minor = None
    if args.command == "capture":
        node = next((node for interface in device["interfaces"] for node in interface["nodes"]
                     if node["node"] == source and node["kind"] == "hidraw"), None)
        if node is None:
            raise ValueError("Select an exact hidraw node listed for this USB device. Use capture-usbmon for serial.")
        major_minor = node["major_minor"]
    else:
        source = f"/sys/kernel/debug/usb/usbmon/{device['bus']}u"

    def still_attached() -> bool:
        try:
            return (path.stat().st_ino == original_inode
                    and _text(path / "devnum") == str(device["address"]))
        except FileNotFoundError:
            return False

    count = 0
    reason = "timeout"
    if not still_attached():
        raise ValueError("USB device address changed. Discover the reader again.")
    with open_read_only(Path(source), major_minor) as fd:
        _emit({"type": "start", "source": source, "device": device["device"], "vid": device["vid"],
               "pid": device["pid"], "bus": device["bus"], "address": device["address"]})
        chunks = read_chunks(fd, args.seconds)
        records = ({"hex": chunk.hex()} for chunk in chunks) if args.command == "capture" else usbmon_records(
            chunks, device["bus"], device["address"]
        )
        try:
            for record in records:
                if not still_attached():
                    raise Disconnected
                count += 1
                _emit({"type": "data", "index": count, "monotonic_ns": time.monotonic_ns(), **record})
                if count == args.limit:
                    reason = "limit"
                    break
            if not still_attached():
                raise Disconnected
        except Disconnected:
            reason = "disconnected"
        except KeyboardInterrupt:
            reason = "interrupted"
    _emit({"type": "end", "reason": reason, "records": count})
    return {"disconnected": 2, "interrupted": 130}.get(reason, 0)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("discover", help="List USB interfaces without opening the devices.")
    direct = commands.add_parser("capture", help="Read a selected hidraw node.")
    direct.add_argument("--node", required=True)
    monitor = commands.add_parser("capture-usbmon", help="Read selected Bulk, Interrupt and Control IN traffic.")
    for command in (direct, monitor):
        command.add_argument("--device", required=True, help="USB sysfs device name from discover.")
        command.add_argument("--seconds", type=_bounded_seconds, default=15.0)
        command.add_argument("--limit", type=_record_limit, default=1000)
    args = parser.parse_args(argv)
    try:
        devices = discover(SYSFS, DEV)
        if args.command == "discover":
            print(json.dumps(devices, indent=2))
            return 0
        device = next((device for device in devices if device["device"] == args.device), None)
        if device is None:
            raise ValueError("USB device not found. Run discover again.")
        return capture(args, device)
    except (OSError, ValueError) as exc:
        print(f"USB diagnostics: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
