from abc import ABC, abstractmethod


class OversizedScanError(ValueError):
    """Okuyucu tek taramayı güvenli boyut sınırları içinde toplayamadı."""


class BaseReader(ABC):
    @abstractmethod
    def read_tags(self, timeout_seconds: float | None = None) -> list[str] | None:
        """Return observed EPCs, an empty poll, or None when the input closes."""

    @abstractmethod
    def close(self) -> None:
        """Close the reader connection."""
