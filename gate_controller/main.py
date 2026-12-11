import argparse
import logging
import sys
import threading
from dataclasses import replace
from pathlib import Path
from gate_controller.config import Config
from gate_controller.hardware.mock_output import MockOutput
from gate_controller.readers.mock_reader import MockReader
from gate_controller.services.api_client import ApiClient
from gate_controller.services.gate_service import GateService
from gate_controller.services.heartbeat import HeartbeatWorker
from gate_controller.storage.event_queue import EventQueue


def setup_logging() -> None:
    log_dir = Path("gate_controller/logs")
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "gate_controller.log"

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def main() -> None:
    setup_logging()
    logger = logging.getLogger(__name__)

    parser = argparse.ArgumentParser(description="Smart Library Gate Controller")
    parser.add_argument("--mode", choices=["mock", "real"], default="mock")
    args = parser.parse_args()

    if args.mode == "real":
        logger.error("Gerçek donanım modu (RGM6001 / GPIO) v0.2 sürümünde desteklenecektir.")
        sys.exit(1)

    config = Config()
    config = replace(config, reader_mode=args.mode.upper())
    logger.info("Device: %s | Mode: %s", config.device_id, args.mode.upper())

    reader = MockReader()
    output = MockOutput(config)
    api_client = ApiClient(config)
    event_queue = EventQueue()
    gate_service = GateService(config, api_client, output, event_queue)

    heartbeat = HeartbeatWorker(api_client, config.heartbeat_interval_seconds)
    heartbeat.start()

    stop_event = threading.Event()

    def retry_loop() -> None:
        while not stop_event.is_set():
            try:
                event_queue.flush(api_client)
            except Exception as exc:
                logger.exception("[QUEUE] Retry döngüsünde hata: %s", exc)
            stop_event.wait(config.event_retry_interval_seconds)

    retry_thread = threading.Thread(target=retry_loop, daemon=True)
    retry_thread.start()

    try:
        while True:
            tags = reader.read_tags()
            if tags is None:
                logger.info("[SYSTEM] Giriş akışı kapandı (EOF), çıkılıyor...")
                break
            if tags:
                try:
                    gate_service.process_tags(tags)
                except Exception as exc:
                    logger.exception("[SYSTEM] Etiket işlenirken beklenmeyen hata: %s", exc)
    except KeyboardInterrupt:
        logger.info("[SYSTEM] Shutting down...")
    finally:
        stop_event.set()
        heartbeat.stop()
        reader.close()
        output.close()
        api_client.close()


if __name__ == "__main__":
    main()