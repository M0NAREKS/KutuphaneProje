import argparse
import logging
import signal
import sys
import threading
import time
from collections.abc import Callable
from logging.handlers import RotatingFileHandler
from pathlib import Path

from gate_controller.config import DEFAULT_ENV_FILE
from gate_controller.hardware.gpio_output import GPIOOutput
from gate_controller.hardware.mock_output import MockOutput
from gate_controller.health import GateMonitor
from gate_controller.readers.base_reader import BaseReader, OversizedScanError, ReaderDisconnected
from gate_controller.runtime import load_runtime
from gate_controller.services.api_client import ApiClient
from gate_controller.services.gate_service import GateService
from gate_controller.services.heartbeat import HeartbeatWorker
from gate_controller.services.tag_filter import TagFilter
from gate_controller.storage.event_queue import EventQueue

logger = logging.getLogger(__name__)


def setup_logging(log_file: Path) -> None:
    log_file.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            RotatingFileHandler(log_file, maxBytes=1024 * 1024, backupCount=3, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def run_read_loop(
    reader: BaseReader,
    gate_service: GateService,
    tag_filter: TagFilter,
    should_stop: Callable[[], bool] = lambda: False,
) -> None:
    def process_batch(tags: list[str] | None) -> None:
        # None sınırı aşan bir grubu, boş liste ise hazır grup olmadığını belirtir.
        if tags is not None and not tags:
            return
        try:
            gate_service.process_tags(tags or [])
        except Exception:
            logger.exception("[SYSTEM] Etiket işlenirken beklenmeyen hata")

    while not should_stop():
        wait = tag_filter.seconds_until_flush(time.monotonic())
        oversized = False
        try:
            tags = reader.read_tags(timeout_seconds=min(wait, 1.0) if wait is not None else 1.0)
        except ReaderDisconnected:
            tag_filter.discard_batch()
            continue
        except OversizedScanError:
            tags = []
            oversized = True
        if should_stop():
            return
        if tags is None:
            process_batch(tag_filter.flush_batch())
            logger.info("[SYSTEM] Giriş akışı kapandı (EOF), çıkılıyor...")
            return

        now = time.monotonic()
        process_batch(tag_filter.flush_ready_batch(now))
        if oversized:
            tag_filter.mark_oversized(now)
        for tag in tags:
            tag_filter.add_tag(tag, now)
        process_batch(tag_filter.flush_ready_batch(now))


def main() -> None:
    parser = argparse.ArgumentParser(description="Smart Library Gate Controller")
    parser.add_argument("--mode", choices=["mock", "real"], help="Override READER_MODE")
    parser.add_argument("--env-file", type=Path, help="Override gate_controller/.env")
    parser.add_argument("--service", action="store_true", help="Keep MOCK running without terminal input")
    args = parser.parse_args()
    monitor = None

    def notify_reader(state: str) -> None:
        if monitor is not None:
            monitor.set_reader(state)

    if args.env_file is not None and not args.env_file.is_file():
        parser.error(f"Environment file does not exist: {args.env_file}")
    try:
        config, output_mode, gpio, reader = load_runtime(
            args.env_file or DEFAULT_ENV_FILE, mode=args.mode, service=args.service,
            notify_reader=notify_reader,
        )
    except ValueError as exc:
        parser.error(str(exc))

    setup_logging(config.log_path)
    logger.info("Device: %s | Reader: %s | Output: %s", config.device_id, config.reader_mode, output_mode.upper())
    shutdown_requested = False

    def request_shutdown(*_) -> None:
        nonlocal shutdown_requested
        shutdown_requested = True

    def should_stop() -> bool:
        return shutdown_requested

    event_queue = EventQueue(config.event_queue_path)
    monitor = GateMonitor(config.status_path, config.reader_mode, output_mode, event_queue.health_counts)
    tag_filter = TagFilter(config.tag_batch_window_ms, config.tag_absence_reset_seconds)
    try:
        api_client = ApiClient(config)
    except ValueError as exc:
        parser.error(str(exc))
    output = (GPIOOutput(config, gpio, notify=monitor.set_gpio)
              if gpio is not None else MockOutput(config, should_stop=should_stop))
    gate_service = GateService(config, api_client, output, event_queue)
    heartbeat = HeartbeatWorker(api_client, config.heartbeat_interval_seconds, monitor)
    stop_event = threading.Event()

    def retry_loop() -> None:
        while not stop_event.is_set():
            try:
                event_queue.flush(api_client, stop_event=stop_event)
            except Exception:
                logger.exception("[QUEUE] Retry döngüsünde hata")
            stop_event.wait(config.event_retry_interval_seconds)

    retry_thread = threading.Thread(target=retry_loop, name="gate-event-retry")
    handlers = {
        sig: signal.signal(sig, request_shutdown)
        for sig in (signal.SIGINT, signal.SIGTERM)
    }
    try:
        monitor.publish()
        heartbeat.start()
        retry_thread.start()
        run_read_loop(reader, gate_service, tag_filter, should_stop)
    finally:
        logger.info("[SYSTEM] Shutting down...")
        stop_event.set()
        output.close()
        heartbeat.stop()
        if retry_thread.ident is not None:
            retry_thread.join()
        reader.close()
        api_client.close()
        monitor.publish(running=False)
        for sig, handler in handlers.items():
            signal.signal(sig, handler)


if __name__ == "__main__":
    main()
