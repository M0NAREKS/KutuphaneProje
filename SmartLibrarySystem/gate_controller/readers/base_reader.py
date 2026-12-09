from abc import ABC, abstractmethod
from typing import List


class BaseReader(ABC):
    @abstractmethod
    def read_tags(self) -> List[str]:
        """Okunan RFID EPC etiketlerinin listesini döner."""
        pass

    @abstractmethod
    def close(self) -> None:
        """Okuyucu bağlantısını temiz bir şekilde kapatır."""
        pass