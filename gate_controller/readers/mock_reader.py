import re
from typing import List, Optional
from gate_controller.readers.base_reader import BaseReader

HEX_EPC_PATTERN = re.compile(r"^[0-9A-F]+$")


class MockReader(BaseReader):
    def read_tags(self) -> Optional[List[str]]:
        try:
            raw_input = input("Enter RFID: ")
        except EOFError:
            return None

        if not raw_input.strip():
            return []

        tags: List[str] = []
        seen = set()
        for item in raw_input.split(","):
            epc = item.strip().upper()
            if not epc:
                continue
            if not HEX_EPC_PATTERN.match(epc):
                print(f"[READER] Geçersiz EPC atlandı: {epc}")
                continue
            if epc not in seen:
                seen.add(epc)
                tags.append(epc)
        return tags

    def close(self) -> None:
        pass