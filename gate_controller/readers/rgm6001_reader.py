"""RFgate protokolü doğrulandığında kullanılacak okuyucuya özgü giriş noktası."""

from gate_controller.readers.base_reader import BaseReader


class RGM6001Reader(BaseReader):
    def read_tags(self, timeout_seconds: float | None = None) -> list[str] | None:
        raise NotImplementedError("RGM6001 USB protokolü için donanım kanıtı gerekiyor.")

    def close(self) -> None:
        pass
