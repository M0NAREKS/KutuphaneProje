import logging
from typing import Any, Dict, List, Optional
import httpx
from gate_controller.config import Config

logger = logging.getLogger(__name__)


class ApiUnavailableError(Exception):
    pass


class InvalidResponseError(Exception):
    pass


class PermanentEventError(Exception):
    pass


class ApiClient:
    def __init__(self, config: Config, client: Optional[httpx.Client] = None) -> None:
        self.config = config
        self._client = client or httpx.Client(
            base_url=config.api_base_url,
            timeout=config.http_timeout_seconds,
            headers={"X-Device-Key": config.device_api_key},
        )

    def verify_tags(self, request_id: str, tags: List[str]) -> Dict[str, Any]:
        payload = {
            "request_id": request_id,
            "device_id": self.config.device_id,
            "rfid_tags": tags,
        }
        try:
            response = self._client.post("/api/v1/gate/verify", json=payload)
        except httpx.RequestError as exc:
            raise ApiUnavailableError(f"Bağlantı hatası: {exc}") from exc

        if response.status_code != 200:
            if response.status_code >= 500:
                raise ApiUnavailableError(f"Sunucu hatası: {response.status_code}")
            raise InvalidResponseError(f"Beklenmeyen durum kodu: {response.status_code}")

        try:
            data = response.json()
        except ValueError as exc:
            raise InvalidResponseError("Geçersiz JSON yanıtı") from exc

        self._validate_verify_response(data, request_id, tags)
        return data

    def _validate_verify_response(
        self,
        data: Dict[str, Any],
        expected_request_id: str,
        expected_tags: Optional[List[str]] = None,
    ) -> None:
        if not isinstance(data, dict):
            raise InvalidResponseError("Yanıt dict değil")
        if data.get("request_id") != expected_request_id:
            raise InvalidResponseError("request_id uyuşmuyor")

        decision = data.get("decision")
        if decision not in ("ALLOW", "DENY", "REVIEW"):
            raise InvalidResponseError("Geçersiz genel karar")

        allowed = data.get("allowed")
        if not isinstance(allowed, bool):
            raise InvalidResponseError("allowed alanı bool değil")
        if allowed != (decision == "ALLOW"):
            raise InvalidResponseError("allowed alanı decision ile tutarsız")

        if data.get("reason") is not None:
            raise InvalidResponseError("Doğrulama yanıtında genel reason bulunmamalı")

        results = data.get("results")
        if not isinstance(results, list) or not results:
            raise InvalidResponseError("results boş veya liste değil")

        decs = []
        seen_epcs = set()
        for r in results:
            if not isinstance(r, dict):
                raise InvalidResponseError("results öğesi dict değil")
            epc = r.get("rfid_epc")
            if not isinstance(epc, str) or not epc or epc in seen_epcs:
                raise InvalidResponseError("Geçersiz veya tekrar eden rfid_epc")
            seen_epcs.add(epc)
            tag_decision = r.get("decision")
            copy_id = r.get("copy_id")
            title = r.get("book_title")
            if tag_decision == "REVIEW":
                valid = (
                    r.get("reason") == "UNKNOWN_TAG"
                    and "copy_id" in r and copy_id is None
                    and "book_title" in r and title is None
                )
            else:
                valid = type(copy_id) is int and isinstance(title, str) and (
                    (tag_decision == "ALLOW" and r.get("reason") == "ACTIVE_LOAN")
                    or (tag_decision == "DENY" and r.get("reason") == "NOT_BORROWED")
                )
            if not valid:
                raise InvalidResponseError("Geçersiz RFID sonuç alanları")
            decs.append(tag_decision)

        if expected_tags is not None and seen_epcs != set(expected_tags):
            raise InvalidResponseError("Dönen EPC'ler gönderilenlerle eşleşmiyor")

        expected = "DENY" if "DENY" in decs else "REVIEW" if "REVIEW" in decs else "ALLOW"
        if decision != expected:
            raise InvalidResponseError("Genel karar sonuçlarla tutarsız")

    def send_event(self, event_payload: Dict[str, Any]) -> None:
        try:
            response = self._client.post("/api/v1/gate/events", json=event_payload)
        except httpx.RequestError as exc:
            raise ApiUnavailableError(f"Bağlantı hatası: {exc}") from exc

        if response.status_code in {200, 201}:
            try:
                data = response.json()
            except ValueError as exc:
                raise InvalidResponseError("Olay yanıtı geçersiz JSON") from exc

            if not isinstance(data, dict) or not (
                data.get("saved") is True or data.get("duplicate") is True
            ):
                raise InvalidResponseError("Olay yanıtında saved/duplicate doğrulanamadı")
            return

        if response.status_code == 409:
            raise PermanentEventError("409 Conflict: Kalıcı olay hatası")
        if response.status_code == 422:
            raise PermanentEventError("422 Unprocessable Entity: Kalıcı olay hatası")
        if response.status_code in {401, 403}:
            logger.error("Yetkilendirme hatası (%s), olay kuyrukta tutuluyor.", response.status_code)
            raise ApiUnavailableError(f"Yetki hatası: {response.status_code}")
        if response.status_code >= 500:
            raise ApiUnavailableError(f"Sunucu hatası: {response.status_code}")
        raise InvalidResponseError(f"Beklenmeyen durum kodu: {response.status_code}")

    def send_heartbeat(self) -> None:
        payload = {
            "device_id": self.config.device_id,
            "reader_mode": self.config.reader_mode,
        }
        try:
            response = self._client.post("/api/v1/devices/heartbeat", json=payload)
        except httpx.RequestError as exc:
            raise ApiUnavailableError(f"Heartbeat bağlantı hatası: {exc}") from exc

        if response.status_code >= 500:
            raise ApiUnavailableError(f"Heartbeat sunucu hatası: {response.status_code}")
        if response.status_code != 200:
            raise InvalidResponseError(f"Heartbeat HTTP {response.status_code}")
        try:
            data = response.json()
        except ValueError as exc:
            raise InvalidResponseError("Heartbeat yanıtı geçersiz JSON") from exc
        if not isinstance(data, dict) or data.get("ok") is not True:
            raise InvalidResponseError("Heartbeat yanıtında ok doğrulanamadı")

    def close(self) -> None:
        self._client.close()