"""Terminal gerektirmeyen MOCK hizmeti için boş tarama kaynağı."""

import time

from gate_controller.readers.base_reader import BaseReader


class IdleReader(BaseReader):
    def read_tags(self, timeout_seconds: float | None = None) -> list[str]:
        time.sleep(1 if timeout_seconds is None else timeout_seconds)
        return []

    def close(self) -> None:
        pass
