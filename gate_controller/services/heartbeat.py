import logging
import threading

from gate_controller.health import GateMonitor
from gate_controller.services.api_client import ApiClient, ApiUnavailableError, HeartbeatServerError, InvalidResponseError

logger = logging.getLogger(__name__)


class HeartbeatWorker:
    def __init__(
        self, api_client: ApiClient, interval_seconds: float = 10.0, monitor: GateMonitor | None = None,
    ) -> None:
        self.api_client = api_client
        self.interval_seconds = interval_seconds
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._monitor = monitor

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
                if self._monitor is None:
                    self.api_client.send_heartbeat()
                else:
                    self.api_client.send_heartbeat(self._monitor.snapshot())
            except (ApiUnavailableError, InvalidResponseError) as exc:
                error = str(exc)
                if error != last_error:
                    logger.warning("[HEARTBEAT] %s", error)
                last_error = error
                if self._monitor is not None:
                    if isinstance(exc, HeartbeatServerError):
                        backend = "unavailable"
                    else:
                        backend = "disconnected" if isinstance(exc, ApiUnavailableError) else "degraded"
                    self._monitor.record_heartbeat(backend, "unavailable")
            except Exception as exc:
                if last_error != "unexpected error":
                    logger.error("health=heartbeat state=unavailable error=%s", type(exc).__name__)
                last_error = "unexpected error"
                if self._monitor is not None:
                    self._monitor.record_heartbeat("unknown", "unavailable")
            else:
                if last_error is not None:
                    logger.info("[HEARTBEAT] Bağlantı yeniden kuruldu")
                last_error = None
                if self._monitor is not None:
                    self._monitor.record_heartbeat("healthy", "healthy")
            self._stop_event.wait(self.interval_seconds)

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join()
