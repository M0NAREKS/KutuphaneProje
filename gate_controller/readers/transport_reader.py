"""Okuyucu protokolü ile veri taşımasını birbirinden ayırır."""

import logging
import re
import time
from collections.abc import Callable
from typing import Protocol

from gate_controller.readers.base_reader import BaseReader, OversizedScanError, ReaderDisconnected
from gate_controller.services.tag_filter import MAX_BATCH_TAGS, MAX_EPC_LENGTH

logger = logging.getLogger(__name__)
HEX = re.compile(rb"[0-9a-fA-F]+")


class Transport(Protocol):
    def read(self, timeout: float) -> bytes | None:
        """Zaman aşımı için None, ayrılma için istisna verir."""
        ...

    def close(self) -> None: ...


class Parser(Protocol):
    def feed(self, chunk: bytes) -> list[str]: ...

    def reset(self) -> None: ...


def _epc(frame: bytes) -> str:
    if len(frame) > MAX_EPC_LENGTH or not HEX.fullmatch(frame):
        raise OversizedScanError("Invalid EPC frame")
    return frame.decode("ascii").upper()


class HexReportParser:
    """Örnek biçim. Raporun tamamı tek ASCII hex EPC olmalıdır."""

    def feed(self, chunk: bytes) -> list[str]:
        return [_epc(chunk)]

    def reset(self) -> None:
        pass


class HexLineParser:
    """Örnek biçim. Her LF veya CRLF ile sonlanan satır tek bir ASCII hex EPC'dir."""

    def __init__(self) -> None:
        self._partial = b""
        self._discarding = False

    def reset(self) -> None:
        self._partial = b""
        self._discarding = False

    def feed(self, chunk: bytes) -> list[str]:
        if self._discarding:
            _, delimiter, chunk = chunk.partition(b"\n")
            if not delimiter:
                return []
            self._discarding = False

        *frames, self._partial = (self._partial + chunk).split(b"\n")
        if len(self._partial) > MAX_EPC_LENGTH + 1:
            self._partial = b""
            self._discarding = True
            raise OversizedScanError("EPC line exceeded maximum length")
        if len(frames) > MAX_BATCH_TAGS:
            raise OversizedScanError("Too many EPC lines")
        return [_epc(frame.removesuffix(b"\r")) for frame in frames]


class TransportReader(BaseReader):
    def __init__(
        self, connect: Callable[[], Transport], parser: Parser, retry_seconds: float = 2,
        notify: Callable[[str], None] = lambda _state: None,
    ) -> None:
        self._connect = connect
        self._parser = parser
        self._retry_seconds = retry_seconds
        self._retry_at = 0.0
        self._transport: Transport | None = None
        self._fault: str | None = None
        self._notify = notify

    def _failed(self, exc: Exception) -> None:
        error = type(exc).__name__
        if error != self._fault:
            logger.warning("hardware=rfid state=disconnected error=%s", error)
            self._fault = error
        self._notify("unavailable" if isinstance(exc, (ImportError, PermissionError)) else "disconnected")
        self.close()
        self._retry_at = time.monotonic() + self._retry_seconds

    def read_tags(self, timeout_seconds: float | None = None) -> list[str]:
        timeout = 1.0 if timeout_seconds is None else max(0, timeout_seconds)
        remaining = self._retry_at - time.monotonic()
        if remaining > 0:
            time.sleep(min(remaining, timeout))
            return []
        try:
            if self._transport is None:
                self._transport = self._connect()
                self._fault = None
                logger.info("hardware=rfid state=connected")
                self._notify("healthy")
            chunk = self._transport.read(timeout)
        except Exception as exc:
            self._failed(exc)
            raise ReaderDisconnected from None
        if chunk is None:
            return []
        try:
            tags = self._parser.feed(chunk)
            if tags:
                self._notify("healthy")
            return tags
        except OversizedScanError:
            logger.warning("hardware=rfid state=invalid_frame")
            self._notify("degraded")
            raise
        except Exception as exc:
            self._failed(exc)
            raise ReaderDisconnected from None

    def close(self) -> None:
        transport, self._transport = self._transport, None
        if transport is not None:
            try:
                transport.close()
            except Exception as exc:
                logger.error("hardware=rfid state=cleanup_failed error=%s", type(exc).__name__)
        self._parser.reset()
