import re
from typing import Dict, List, Optional

_HEX_PATTERN = re.compile(r"^[0-9A-F]+$")
MAX_EPC_LENGTH = 256
MAX_BATCH_TAGS = 256


class TagFilter:
    def __init__(self, batch_window_ms: int = 500, absence_reset_seconds: float = 2.0) -> None:
        self.batch_window_seconds = batch_window_ms / 1000.0
        self.absence_reset_seconds = absence_reset_seconds
        self._last_seen: Dict[str, float] = {}
        self._batch_start: Optional[float] = None
        self._current_batch: List[str] = []
        self._oversized = False

    @staticmethod
    def normalize_epc(epc: str) -> str:
        cleaned = epc.strip().upper()
        if not cleaned or not _HEX_PATTERN.fullmatch(cleaned):
            return ""
        return cleaned

    def add_tag(self, raw_epc: str, now: float) -> None:
        if self._oversized:
            return
        epc = self.normalize_epc(raw_epc)
        if not epc:
            return
        if len(epc) > MAX_EPC_LENGTH:
            self.mark_oversized(now)
            return

        last_time = self._last_seen.get(epc)
        self._last_seen[epc] = now

        if last_time is not None and (now - last_time) < self.absence_reset_seconds:
            return

        if self._batch_start is None:
            self._batch_start = now

        if epc not in self._current_batch:
            if len(self._current_batch) == MAX_BATCH_TAGS:
                self.mark_oversized(now)
            else:
                self._current_batch.append(epc)

    def mark_oversized(self, now: float) -> None:
        self._oversized = True
        self._last_seen.clear()
        if self._batch_start is None:
            self._batch_start = now

    def seconds_until_flush(self, now: float) -> float | None:
        if self._batch_start is None:
            return None
        return max(0.0, self._batch_start + self.batch_window_seconds - now)

    def flush_ready_batch(self, now: float) -> List[str] | None:
        self._last_seen = {
            epc: seen_at
            for epc, seen_at in self._last_seen.items()
            if now - seen_at < self.absence_reset_seconds
        }
        if self.seconds_until_flush(now) == 0:
            return self.flush_batch()
        return []

    def flush_batch(self) -> List[str] | None:
        ready = None if self._oversized else self._current_batch
        self._current_batch = []
        self._batch_start = None
        self._oversized = False
        return ready

    def discard_batch(self) -> None:
        for epc in self._current_batch:
            self._last_seen.pop(epc, None)
        self.flush_batch()
