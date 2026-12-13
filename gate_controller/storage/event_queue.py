import json
import logging
import sqlite3
from contextlib import closing
from pathlib import Path
from threading import Event, Lock
from typing import Any, Dict, List
from gate_controller.config import DEFAULT_QUEUE_PATH
from gate_controller.services.api_client import (
    ApiClient,
    ApiUnavailableError,
    InvalidResponseError,
    PermanentEventError,
)

logger = logging.getLogger(__name__)
RETRY_BATCH_SIZE = 100
INVALID_PAYLOAD = "Invalid queued event payload"


def _read_payload(event_id: str, raw_payload: str) -> dict[str, Any] | None:
    try:
        payload = json.loads(raw_payload)
    except (ValueError, TypeError, RecursionError):
        return None
    if isinstance(payload, dict) and payload.get("event_id") == event_id:
        return payload
    return None


class EventQueue:
    def __init__(self, db_path: str | Path = DEFAULT_QUEUE_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._delivery_lock = Lock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(str(self.db_path))

    def _init_db(self) -> None:
        conn = self._connect()
        try:
            with conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS pending_events (
                        event_id TEXT PRIMARY KEY,
                        payload TEXT NOT NULL,
                        status TEXT NOT NULL DEFAULT 'PENDING',
                        error_reason TEXT,
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                    )
                    """
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS pending_events_status ON pending_events(status)"
                )
        finally:
            conn.close()

    def enqueue(self, payload: Dict[str, Any]) -> None:
        conn = self._connect()
        try:
            with conn:
                conn.execute(
                    "INSERT OR IGNORE INTO pending_events (event_id, payload, status) VALUES (?, ?, 'PENDING')",
                    (payload["event_id"], json.dumps(payload)),
                )
        finally:
            conn.close()

    def save_failed(self, payload: Dict[str, Any], reason: str) -> None:
        conn = self._connect()
        try:
            with conn:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO pending_events (event_id, payload, status, error_reason)
                    VALUES (?, ?, 'FAILED', ?)
                    """,
                    (payload["event_id"], json.dumps(payload), reason),
                )
        finally:
            conn.close()

    def get_pending_events(self) -> List[Dict[str, Any]]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT event_id, payload FROM pending_events WHERE status = 'PENDING' ORDER BY rowid ASC"
            ).fetchall()
            return [json.loads(row[1]) for row in rows]
        finally:
            conn.close()

    def health_counts(self) -> tuple[int, int]:
        # Sağlık ölçümü olay gövdelerini okumaz ve yazma kilidini uzun süre beklemez.
        with closing(sqlite3.connect(self.db_path.resolve().as_uri() + "?mode=ro", uri=True, timeout=0.2)) as conn:
            rows = dict(conn.execute("SELECT status, count(*) FROM pending_events GROUP BY status"))
        return rows.get("PENDING", 0), rows.get("FAILED", 0)

    def get_failed_events(self) -> List[Dict[str, Any]]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT event_id, payload, error_reason FROM pending_events "
                "WHERE status = 'FAILED' ORDER BY rowid ASC"
            ).fetchall()
            return [
                _read_payload(event_id, payload) or {"event_id": event_id, "error_reason": reason}
                for event_id, payload, reason in rows
            ]
        finally:
            conn.close()

    def mark_sent(self, event_id: str) -> None:
        conn = self._connect()
        try:
            with conn:
                conn.execute("DELETE FROM pending_events WHERE event_id = ?", (event_id,))
        finally:
            conn.close()

    def mark_failed(self, event_id: str, reason: str) -> None:
        conn = self._connect()
        try:
            with conn:
                conn.execute(
                    "UPDATE pending_events SET status = 'FAILED', error_reason = ? WHERE event_id = ?",
                    (reason, event_id),
                )
        finally:
            conn.close()

    def deliver(self, event_id: str, api_client: ApiClient) -> bool:
        """Deliver a pending event and report whether delivery can continue."""
        with self._delivery_lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    "SELECT payload FROM pending_events WHERE event_id = ? AND status = 'PENDING'",
                    (event_id,),
                ).fetchone()
            finally:
                conn.close()
            if row is None:
                return True

            payload = _read_payload(event_id, row[0])
            if payload is None:
                logger.error("[EVENT] Bozuk yerel olay kaydı (%r)", event_id)
                self.mark_failed(event_id, INVALID_PAYLOAD)
                return True
            # Pending events created before v0.1 may carry a noncanonical reason.
            if payload.get("decision") == "ERROR" and payload.get("reason") in ("API_ERROR", "UNEXPECTED_ERROR"):
                payload["reason"] = "INVALID_RESPONSE"

            try:
                api_client.send_event(payload)
            except PermanentEventError as exc:
                logger.error("[EVENT] Kalıcı olay hatası (%s): %s", event_id, exc)
                self.mark_failed(event_id, str(exc))
            except (ApiUnavailableError, InvalidResponseError) as exc:
                logger.warning("[EVENT] Yerel kuyrukta tutuluyor (%s): %s", event_id, exc)
                return False
            else:
                self.mark_sent(event_id)
            return True

    def flush(self, api_client: ApiClient, stop_event: Event | None = None) -> None:
        with closing(self._connect()) as conn:
            events = conn.execute(
                "SELECT event_id FROM pending_events WHERE status = 'PENDING' ORDER BY rowid LIMIT ?",
                (RETRY_BATCH_SIZE,),
            ).fetchall()
        for (event_id,) in events:
            if stop_event is not None and stop_event.is_set():
                return
            if not self.deliver(event_id, api_client):
                return
