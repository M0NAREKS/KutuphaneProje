import select
import sys

from gate_controller.readers.base_reader import BaseReader
from gate_controller.services.tag_filter import TagFilter


class MockReader(BaseReader):
    def __init__(self) -> None:
        self._buffer = b""
        self._prompted = False

    def read_tags(self, timeout_seconds: float | None = None) -> list[str] | None:
        try:
            if timeout_seconds is None:
                line = input("Enter RFID: ")
            else:
                line = self._poll_line(timeout_seconds)
                if line is None:
                    return []
        except EOFError:
            return None

        tags = []
        for item in line.split(","):
            epc = TagFilter.normalize_epc(item)
            if epc and epc not in tags:
                tags.append(epc)
            elif not epc and item.strip():
                print(f"[READER] Geçersiz EPC atlandı: {item.strip()}")
        return tags

    def _poll_line(self, timeout_seconds: float) -> str | None:
        if not self._prompted:
            print("Enter RFID: ", end="", flush=True)
            self._prompted = True

        # Poll Linux terminal or pipe. Read available bytes once to avoid blocking
        # for a partial line or hiding additional lines in a text stream buffer.
        if b"\n" not in self._buffer:
            if not select.select([sys.stdin], [], [], timeout_seconds)[0]:
                return None
            chunk = sys.stdin.buffer.read1(4096)
            if not chunk:
                if not self._buffer:
                    raise EOFError
                self._buffer += b"\n"
            else:
                self._buffer += chunk
                if b"\n" not in self._buffer:
                    return None

        line, _, self._buffer = self._buffer.partition(b"\n")
        self._prompted = False
        return line.decode(sys.stdin.encoding or "utf-8", errors="replace")

    def close(self) -> None:
        pass
