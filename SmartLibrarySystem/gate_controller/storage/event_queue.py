import json
import logging
import sqlite3
from pathlib import Path
from typing import Any, Dict, List
from gate_controller.services.api_client import (
    ApiClient,
    ApiUnavailableError,
    InvalidResponseError,
    PermanentEventError,
)

logger = logging.getLogger(__name__)


class EventQueue:
    def __init__(self, db_path: str = "gate_controller/storage/events.db") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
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

    def get_failed_events(self) -> List[Dict[str, Any]]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT event_id, payload FROM pending_events WHERE status = 'FAILED' ORDER BY rowid ASC"
            ).fetchall()
            return [json.loads(row[1]) for row in rows]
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

    def flush(self, api_client: ApiClient) -> None:
        for payload in self.get_pending_events():
            event_id = payload["event_id"]
            try:
                api_client.send_event(payload)
                self.mark_sent(event_id)
            except PermanentEventError as exc:
                logger.error("Kalıcı olay hatası (%s): %s", event_id, exc)
                self.mark_failed(event_id, str(exc))
            except (ApiUnavailableError, InvalidResponseError):
                break
            except Exception as exc:
                logger.exception("Kuyruk gönderiminde beklenmeyen hata: %s", exc)
                