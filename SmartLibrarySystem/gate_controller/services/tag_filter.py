import re
from typing import Dict, List, Optional

_HEX_PATTERN = re.compile(r"^[0-9A-F]+$")


class TagFilter:
    def __init__(self, batch_window_ms: int = 500, absence_reset_seconds: float = 2.0) -> None:
        self.batch_window_seconds = batch_window_ms / 1000.0
        self.absence_reset_seconds = absence_reset_seconds
        self._last_seen: Dict[str, float] = {}
        self._batch_start: Optional[float] = None
        self._current_batch: List[str] = []

    @staticmethod
    def normalize_epc(epc: str) -> str:
        cleaned = epc.strip().upper()
        if not cleaned or not _HEX_PATTERN.fullmatch(cleaned):
            return ""
        return cleaned

    def add_tag(self, raw_epc: str, now: float) -> None:
        epc = self.normalize_epc(raw_epc)
        if not epc:
            return

        last_time = self._last_seen.get(epc)
        self._last_seen[epc] = now

        if last_time is not None and (now - last_time) < self.absence_reset_seconds:
            return

        if self._batch_start is None:
            self._batch_start = now

        if epc not in self._current_batch:
            self._current_batch.append(epc)

    def flush_ready_batch(self, now: float) -> List[str]:
        if self._batch_start is None or not self._current_batch:
            return []

        if (now - self._batch_start) >= self.batch_window_seconds:
            ready = list(self._current_batch)
            self._current_batch.clear()
            self._batch_start = None
            return ready

        return []