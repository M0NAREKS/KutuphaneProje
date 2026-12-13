"""Kapıyı başlatmadan yapılandırma ve aygıt görünürlüğü kontrolü."""

import argparse
import importlib.util
import json
import os
import re
from pathlib import Path

from gate_controller.config import DEFAULT_ENV_FILE, read_environment
from gate_controller.readers.usb_transport import find_reader_node
from gate_controller.runtime import load_runtime
from gate_controller.services.api_client import ApiClient


def inspect(path: Path, *, service: bool = False) -> dict:
    if not path.is_file():
        raise ValueError("Gate configuration file does not exist")
    config, output_mode, _, _ = load_runtime(path, service=service)
    api = ApiClient(config)
    api.close()

    env = read_environment(path)
    result: dict[str, str] = {
        "configuration": "ready",
        "reader": "simulated" if config.reader_mode == "MOCK" else "unavailable",
        "gpio": "simulated" if output_mode == "mock" else "unavailable",
    }
    if config.reader_mode == "REAL":
        serial = env["RFID_TRANSPORT"].strip().lower() == "serial"
        if not serial or importlib.util.find_spec("serial") is not None:
            try:
                node = find_reader_node(
                    env["RFID_USB_DEVICE"].strip(), env["RFID_USB_INTERFACE"].strip(),
                    env["RFID_USB_VID_PID"].strip().lower(), "tty" if serial else "hidraw",
                )
            except OSError:
                result["reader"] = "disconnected"
            else:
                mode = os.R_OK | os.W_OK if serial else os.R_OK
                expected = os.environ.get("SMARTLIBRARY_READER_DEVICE")
                expected_node = expected and os.path.realpath(expected) == node["node"]
                result["reader"] = "ready" if (not service or expected_node) and os.access(
                    node["node"], mode,
                ) else "unavailable"
    if output_mode == "gpio":
        selected = os.environ.get("SMARTLIBRARY_GPIO_DEVICE")
        devices = [Path(selected)] if selected else list(Path("/dev").glob("gpiochip*"))
        if all(importlib.util.find_spec(package) is not None for package in ("gpiozero", "lgpio")):
            result["gpio"] = "ready" if (not service or selected) and any(
                re.fullmatch(r"gpiochip[0-9]+", device.name) and os.access(device, os.R_OK | os.W_OK)
                for device in devices
            ) else "unavailable"
    for state_file in (config.event_queue_path, config.status_path, config.log_path):
        parent = state_file.parent
        if service and (not parent.is_dir() or not os.access(parent, os.W_OK | os.X_OK)
                        or state_file.exists() and not os.access(state_file, os.W_OK)):
            raise ValueError("Service state or log directory is not writable")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    parser.add_argument("--service", action="store_true")
    parser.add_argument("--require-hardware", action="store_true")
    args = parser.parse_args()
    try:
        result = inspect(args.env_file, service=args.service)
    except (OSError, ValueError, ImportError):
        print(json.dumps({"configuration": "invalid", "state": "unavailable"}))
        return 2
    degraded = any(result[kind] in {"disconnected", "unavailable"} for kind in ("reader", "gpio"))
    print(json.dumps({**result, "state": "degraded" if degraded else "healthy"}))
    return 1 if degraded and args.require_hardware else 0


if __name__ == "__main__":
    raise SystemExit(main())
