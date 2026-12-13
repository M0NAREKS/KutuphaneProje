"""Kapı denetleyicisinin gizli bilgi içermeyen yerel sağlık görünümü."""

import argparse
import json
import logging
import math
import os
import tempfile
import threading
import time
from collections.abc import Callable
from pathlib import Path

from gate_controller.config import DEFAULT_ENV_FILE, Config

logger = logging.getLogger(__name__)
STATES = {"unknown", "healthy", "degraded", "disconnected", "unavailable"}
COMPONENTS = ("reader", "gpio", "backend", "heartbeat", "queue")
MAX_COUNT = 2**31 - 1
MAX_STATUS_BYTES = 4096
STATUS_FORMAT = "smartlibrary.gate-health/1"


def _load_record(path: Path) -> dict:
    if path.is_symlink() or not path.is_file():
        raise ValueError("Not a regular status file")
    with path.open("rb") as source:
        raw = source.read(MAX_STATUS_BYTES + 1)
    if len(raw) > MAX_STATUS_BYTES:
        raise ValueError("Status file exceeded its size limit")
    record = json.loads(raw)
    if not isinstance(record, dict) or record.get("format") != STATUS_FORMAT:
        raise ValueError("Not a Smart Library status file")
    return record


class GateMonitor:
    def __init__(self, path: Path, reader_mode: str, output_mode: str, count_queue: Callable[[], tuple[int, int]]) -> None:
        self.path = path
        self.output_mode = output_mode
        self.count_queue = count_queue
        self._lock = threading.Lock()
        self._status = dict.fromkeys(COMPONENTS, "unknown")
        if reader_mode == "MOCK":
            self._status["reader"] = "healthy"
        if output_mode == "mock":
            self._status["gpio"] = "healthy"
        self._write_failed = False

    def set_reader(self, status: str) -> None:
        with self._lock:
            self._status["reader"] = status

    def set_gpio(self, status: str) -> None:
        with self._lock:
            self._status["gpio"] = status

    def snapshot(self) -> dict:
        with self._lock:
            status = self._status.copy()
        try:
            pending, failed = self.count_queue()
            status["queue"] = "degraded" if pending or failed else "healthy"
        except Exception:
            pending = failed = None
            status["queue"] = "unavailable"
        return {
            **status, "output_mode": self.output_mode,
            "pending": min(pending, MAX_COUNT) if pending is not None else None,
            "failed": min(failed, MAX_COUNT) if failed is not None else None,
        }

    def record_heartbeat(self, backend: str, heartbeat: str) -> None:
        with self._lock:
            self._status["backend"] = backend
            self._status["heartbeat"] = heartbeat
        self.publish()

    def publish(self, *, running: bool = True) -> None:
        record = {"format": STATUS_FORMAT, "observed_at": time.time(), "running": running, "health": self.snapshot()}
        temporary = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            if self.path.exists() or self.path.is_symlink():
                _load_record(self.path)
            with tempfile.NamedTemporaryFile(
                dir=self.path.parent, prefix=".gate-status-", mode="w", encoding="utf-8", delete=False,
            ) as target:
                temporary = Path(target.name)
                json.dump(record, target, separators=(",", ":"))
            os.replace(temporary, self.path)
            self._write_failed = False
        except (OSError, ValueError, RecursionError) as exc:
            if not self._write_failed:
                logger.warning("health=local_status state=unavailable error=%s", type(exc).__name__)
                self._write_failed = True
        finally:
            if temporary is not None:
                try:
                    temporary.unlink(missing_ok=True)
                except OSError:
                    pass


def read_report(path: Path, *, max_age: float) -> dict:
    # Bozulmuş dosyadaki keyfi metinleri komut çıktısına aktarma.
    try:
        record = _load_record(path)
        observed_at = record["observed_at"]
        health = record["health"]
        running = record["running"]
        if type(observed_at) not in (float, int) or not math.isfinite(observed_at) or type(running) is not bool:
            raise ValueError
        result = {key: str(health[key]) for key in COMPONENTS}
        if any(value not in STATES for value in result.values()):
            raise ValueError
        output_mode = health["output_mode"]
        if output_mode not in ("mock", "gpio"):
            raise ValueError
        result["output_mode"] = output_mode
        for key in ("pending", "failed"):
            value = health[key]
            if value is not None and (type(value) is not int or not 0 <= value <= MAX_COUNT):
                raise ValueError
            result[key] = value
    except (OSError, KeyError, TypeError, ValueError, RecursionError, OverflowError):
        return {"state": "unavailable", "health": None}

    age = time.time() - observed_at
    if not running or age < 0 or age > max_age:
        return {"state": "disconnected", "health": None}
    states = {result[key] for key in COMPONENTS}
    if states == {"healthy"}:
        state = "healthy"
    elif "unavailable" in states:
        state = "unavailable"
    else:
        state = "degraded"
    return {"state": state, "health": result}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    args = parser.parse_args()
    try:
        config = Config.from_env(args.env_file)
    except ValueError:
        print(json.dumps({"state": "unavailable", "health": None}))
        return 1
    report = read_report(config.status_path, max_age=max(30.0, 2.0 * config.heartbeat_interval_seconds))
    print(json.dumps(report))
    return 0 if report["state"] == "healthy" else 1


if __name__ == "__main__":
    raise SystemExit(main())
