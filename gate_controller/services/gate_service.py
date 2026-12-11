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
)
from gate_controller.services.tag_filter import MAX_BATCH_TAGS, MAX_EPC_LENGTH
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
        reason = None
        results: List[Dict[str, Any]] = []

        try:
            if not tags or len(tags) > MAX_BATCH_TAGS or any(len(tag) > MAX_EPC_LENGTH for tag in tags):
                tags = []
                raise InvalidResponseError("Tarama boyut sınırları aşıldı")
            response = self.api_client.verify_tags(request_id, tags)
            decision = response["decision"]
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
            reason = "INVALID_RESPONSE"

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

        logger.info("[RESULT] %s", decision)

        try:
            self.output.show_decision(decision)
        except Exception as exc:
            logger.exception("[OUTPUT] Çıktı gösterilirken hata: %s", exc)

        # Sunucuya ulaşılamayan bir taramadan hemen sonra ikinci zaman aşımını
        # beklemek yerine, kalıcı kaydı arka plan yeniden denemesine bırak.
        if reason != "API_UNAVAILABLE":
            self.event_queue.deliver(request_id, self.api_client)
        return decision
