import argparse
import logging
import sys
import threading
import time
from pathlib import Path

from gate_controller.config import DEFAULT_ENV_FILE, Config
from gate_controller.hardware.mock_output import MockOutput
from gate_controller.readers.base_reader import BaseReader
from gate_controller.readers.mock_reader import MockReader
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
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def run_read_loop(reader: BaseReader, gate_service: GateService, tag_filter: TagFilter) -> None:
    def process_batch(tags: list[str]) -> None:
        if tags:
            try:
                gate_service.process_tags(tags)
            except Exception:
                logger.exception("[SYSTEM] Etiket işlenirken beklenmeyen hata")

    while True:
        wait = tag_filter.seconds_until_flush(time.monotonic())
        tags = reader.read_tags(timeout_seconds=wait if wait is not None else 1.0)
        if tags is None:
            process_batch(tag_filter.flush_batch())
            logger.info("[SYSTEM] Giriş akışı kapandı (EOF), çıkılıyor...")
            return

        now = time.monotonic()
        process_batch(tag_filter.flush_ready_batch(now))
        for tag in tags:
            tag_filter.add_tag(tag, now)
        process_batch(tag_filter.flush_ready_batch(now))


def main() -> None:
    parser = argparse.ArgumentParser(description="Smart Library Gate Controller")
    parser.add_argument("--mode", choices=["mock", "real"], help="Override READER_MODE")
    parser.add_argument("--env-file", type=Path, help="Override gate_controller/.env")
    args = parser.parse_args()

    if args.env_file is not None and not args.env_file.is_file():
        parser.error(f"Environment file does not exist: {args.env_file}")
    try:
        config = Config.from_env(args.env_file or DEFAULT_ENV_FILE, mode=args.mode)
    except ValueError as exc:
        parser.error(str(exc))
    if config.reader_mode == "REAL":
        parser.error("Gerçek donanım modu (RGM6001 / GPIO) v0.2 sürümünde desteklenecektir.")

    setup_logging(config.log_path)
    logger.info("Device: %s | Mode: %s", config.device_id, config.reader_mode)
    reader = MockReader()
    output = MockOutput(config)
    event_queue = EventQueue(config.event_queue_path)
    tag_filter = TagFilter(config.tag_batch_window_ms, config.tag_absence_reset_seconds)
    api_client = ApiClient(config)
    gate_service = GateService(config, api_client, output, event_queue)
    heartbeat = HeartbeatWorker(api_client, config.heartbeat_interval_seconds)
    stop_event = threading.Event()

    def retry_loop() -> None:
        while not stop_event.is_set():
            try:
                event_queue.flush(api_client, stop_event=stop_event)
            except Exception:
                logger.exception("[QUEUE] Retry döngüsünde hata")
            stop_event.wait(config.event_retry_interval_seconds)

    retry_thread = threading.Thread(target=retry_loop, name="gate-event-retry")
    try:
        heartbeat.start()
        retry_thread.start()
        run_read_loop(reader, gate_service, tag_filter)
    except KeyboardInterrupt:
        logger.info("[SYSTEM] Shutting down...")
    finally:
        stop_event.set()
        if retry_thread.ident is not None:
            retry_thread.join()
        heartbeat.stop()
        reader.close()
        output.close()
        api_client.close()


if __name__ == "__main__":
    main()
