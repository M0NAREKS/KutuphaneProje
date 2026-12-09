"""RGM6001 UHF RFID reader implementation (planned for v0.2)."""
from gate_controller.readers.base_reader import BaseReader


class RGM6001Reader(BaseReader):
    def read_tags(self):
        raise NotImplementedError("RGM6001Reader v0.2 sürümünde eklenecektir.")

    def close(self) -> None:
        pass