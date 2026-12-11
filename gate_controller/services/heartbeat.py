import logging
import threading

from gate_controller.services.api_client import ApiClient, ApiUnavailableError, InvalidResponseError

logger = logging.getLogger(__name__)


class HeartbeatWorker:
    def __init__(self, api_client: ApiClient, interval_seconds: float = 10.0) -> None:
        self.api_client = api_client
        self.interval_seconds = interval_seconds
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, name="gate-heartbeat")
        self._thread.start()

    def _run(self) -> None:
        last_error = None
        while not self._stop_event.is_set():
            try:
                self.api_client.send_heartbeat()
            except (ApiUnavailableError, InvalidResponseError) as exc:
                error = str(exc)
                if error != last_error:
                    logger.warning("[HEARTBEAT] %s", error)
                last_error = error
            except Exception:
                logger.exception("[HEARTBEAT] Beklenmeyen hata")
                last_error = "unexpected error"
            else:
                if last_error is not None:
                    logger.info("[HEARTBEAT] Bağlantı yeniden kuruldu")
                last_error = None
            self._stop_event.wait(self.interval_seconds)

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join()
