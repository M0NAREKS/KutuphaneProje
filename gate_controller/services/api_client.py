import logging
import ssl
from typing import Any, Dict, List, Optional
import httpx
from gate_controller.config import Config

logger = logging.getLogger(__name__)


class ApiUnavailableError(Exception):
    pass


class HeartbeatServerError(ApiUnavailableError):
    """Sunucuya erişildi ancak heartbeat sunucuda tamamlanamadı."""


class InvalidResponseError(Exception):
    pass


class PermanentEventError(Exception):
    pass


class ApiClient:
    def __init__(self, config: Config, client: Optional[httpx.Client] = None) -> None:
        self.config = config
        if client is None:
            tls = ssl.create_default_context()
            if config.tls_ca_file is not None:
                try:
                    tls.load_verify_locations(cafile=config.tls_ca_file)
                except (ssl.SSLError, OSError):
                    raise ValueError("TLS_CA_FILE must contain a readable PEM CA certificate") from None
            client = httpx.Client(
                base_url=config.api_base_url,
                timeout=config.http_timeout_seconds,
                headers={"X-Device-Key": config.device_api_key},
                verify=tls,
                trust_env=False,
                follow_redirects=False,
            )
        self._client = client

    def _post(self, path: str, payload: Dict[str, Any]) -> httpx.Response:
        try:
            return self._client.post(path, json=payload)
        except httpx.RequestError as exc:
            # Taşıma katmanının ham hata metni URL veya kimlik bilgisi içerebilir.
            raise ApiUnavailableError(f"Bağlantı hatası: {type(exc).__name__}") from None

    def verify_tags(self, request_id: str, tags: List[str]) -> Dict[str, Any]:
        payload = {
            "request_id": request_id,
            "device_id": self.config.device_id,
            "rfid_tags": tags,
        }
        response = self._post("/api/v1/gate/verify", payload)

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
        response = self._post("/api/v1/gate/events", event_payload)

        if response.status_code in {200, 201}:
            try:
                data = response.json()
            except ValueError as exc:
                raise InvalidResponseError("Olay yanıtı geçersiz JSON") from exc

            if not isinstance(data, dict):
                raise InvalidResponseError("Olay yanıtı JSON nesnesi olmalı")
            saved, duplicate = data.get("saved"), data.get("duplicate")
            if not isinstance(saved, bool) or not isinstance(duplicate, bool) or not (saved or duplicate):
                raise InvalidResponseError("Olay yanıtında saved/duplicate doğrulanamadı")
            if response.status_code == 201 and (not saved or duplicate):
                raise InvalidResponseError("201 olay yanıtında kayıt onaylanmadı")
            return

        if response.status_code == 409:
            raise PermanentEventError("409 Conflict: Kalıcı olay hatası")
        if response.status_code == 413:
            raise PermanentEventError("413 Content Too Large: Kalıcı olay hatası")
        if response.status_code == 422:
            raise PermanentEventError("422 Unprocessable Entity: Kalıcı olay hatası")
        if response.status_code in {401, 403}:
            logger.error("Yetkilendirme hatası (%s), olay kuyrukta tutuluyor.", response.status_code)
            raise ApiUnavailableError(f"Yetki hatası: {response.status_code}")
        if response.status_code >= 500:
            raise ApiUnavailableError(f"Sunucu hatası: {response.status_code}")
        raise InvalidResponseError(f"Beklenmeyen durum kodu: {response.status_code}")

    def send_heartbeat(self, health: dict | None = None) -> None:
        payload = {
            "device_id": self.config.device_id,
            "reader_mode": self.config.reader_mode,
        }
        if health is not None:
            payload["health"] = health
        response = self._post("/api/v1/devices/heartbeat", payload)

        if response.status_code >= 500:
            raise HeartbeatServerError(f"Heartbeat sunucu hatası: {response.status_code}")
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
