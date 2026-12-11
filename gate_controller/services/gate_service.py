import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List
from gate_controller.config import Config
from gate_controller.hardware.base_output import BaseOutput
from gate_controller.services.api_client import (
    ApiClient,
    ApiUnavailableError,
    InvalidResponseError,
    PermanentEventError,
)
from gate_controller.storage.event_queue import EventQueue

logger = logging.getLogger(__name__)


class GateService:
    def __init__(
        self,
        config: Config,
        api_client: ApiClient,
        output: BaseOutput,
        event_queue: EventQueue,
    ) -> None:
        self.config = config
        self.api_client = api_client
        self.output = output
        self.event_queue = event_queue

    def process_tags(self, tags: List[str]) -> str:
        request_id = str(uuid.uuid4())
        decision = "ERROR"
        reason = "API_ERROR"
        results: List[Dict[str, Any]] = []

        try:
            response = self.api_client.verify_tags(request_id, tags)
            decision = response["decision"]
            reason = response.get("reason")
            results = response.get("results", [])
        except ApiUnavailableError as exc:
            logger.warning("[API] Unavailable: %s", exc)
            decision = "ERROR"
            reason = "API_UNAVAILABLE"
        except InvalidResponseError as exc:
            logger.warning("[API] Invalid response: %s", exc)
            decision = "ERROR"
            reason = "INVALID_RESPONSE"
        except Exception as exc:
            logger.exception("[API] Beklenmeyen hata: %s", exc)
            decision = "ERROR"
            reason = "UNEXPECTED_ERROR"

        logger.info("[RESULT] %s", decision)

        try:
            self.output.show_decision(decision)
        except Exception as exc:
            logger.exception("[OUTPUT] Çıktı gösterilirken hata: %s", exc)

        event_payload = {
            "event_id": request_id,
            "device_id": self.config.device_id,
            "rfid_tags": tags,
            "decision": decision,
            "reason": reason,
            "results": results,
            "observed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }

        self.event_queue.enqueue(event_payload)

        try:
            self.api_client.send_event(event_payload)
            self.event_queue.mark_sent(request_id)
        except PermanentEventError as exc:
            logger.error("[EVENT] Kalıcı hata: %s", exc)
            self.event_queue.mark_failed(request_id, str(exc))
        except (ApiUnavailableError, InvalidResponseError) as exc:
            logger.warning("[LOG] Event queued locally (%s)", exc)
        except Exception as exc:
            logger.exception("[EVENT] Beklenmeyen hata, kuyrukta tutuluyor: %s", exc)

        return decision