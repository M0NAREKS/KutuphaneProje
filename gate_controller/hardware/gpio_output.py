"""Raspberry Pi GPIO output implementation (planned for v0.2)."""
from gate_controller.hardware.base_output import BaseOutput


class GPIOOutput(BaseOutput):
    def show_decision(self, decision: str) -> None:
        raise NotImplementedError("GPIOOutput v0.2 sürümünde eklenecektir.")

    def close(self) -> None:
        pass