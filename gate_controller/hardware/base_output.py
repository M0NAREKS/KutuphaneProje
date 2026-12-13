from abc import ABC, abstractmethod


class BaseOutput(ABC):
    @abstractmethod
    def show_decision(self, decision: str) -> None:
        """Karara göre LED ve buzzer davranışını uygular (ALLOW, DENY, REVIEW, ERROR)."""
        pass

    @abstractmethod
    def close(self) -> None:
        """Çıktı pinlerini/kaynaklarını kapatır."""
        pass