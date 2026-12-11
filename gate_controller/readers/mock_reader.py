import select
import sys

from gate_controller.readers.base_reader import BaseReader, OversizedScanError
from gate_controller.services.tag_filter import MAX_BATCH_TAGS, MAX_EPC_LENGTH, TagFilter

MAX_SCAN_LINE_BYTES = MAX_BATCH_TAGS * (MAX_EPC_LENGTH + 1)


class MockReader(BaseReader):
    def __init__(self) -> None:
        self._buffer = b""
        self._prompted = False
        self._discarding = False

    def read_tags(self, timeout_seconds: float | None = None) -> list[str] | None:
        try:
            if timeout_seconds is None:
                line = input("Enter RFID: ")
                if len(line.encode("utf-8")) > MAX_SCAN_LINE_BYTES:
                    raise OversizedScanError
            else:
                line = self._poll_line(timeout_seconds)
                if line is None:
                    return []
        except EOFError:
            return None

        tags = {}
        for item in line.split(","):
            epc = TagFilter.normalize_epc(item)
            if epc:
                tags[epc] = None
                if len(tags) > MAX_BATCH_TAGS or len(epc) > MAX_EPC_LENGTH:
                    raise OversizedScanError
            elif item.strip():
                print("[READER] Geçersiz EPC atlandı")
        return list(tags)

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
            if not chunk and not self._buffer:
                raise EOFError
            if self._discarding:
                _, newline, chunk = chunk.partition(b"\n")
                if not newline:
                    return None
                self._discarding = False
                self._prompted = False
            self._buffer += chunk or b"\n"

        line, newline, rest = self._buffer.partition(b"\n")
        if len(line) > MAX_SCAN_LINE_BYTES:
            self._buffer = rest
            self._discarding = not newline
            self._prompted = self._discarding
            raise OversizedScanError
        if not newline:
            return None

        self._buffer = rest
        self._prompted = False
        return line.decode(sys.stdin.encoding or "utf-8", errors="replace")

    def close(self) -> None:
        pass
