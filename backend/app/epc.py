"""RFID EPC normalleştirme (docs/api-contract.md bölüm 6.1).

EPC metin olarak işlenir: baştaki/sondaki boşluklar atılır, büyük harfe çevrilir,
baştaki sıfırlar korunur. Boş veya onaltılık olmayan değer reddedilir.
"""

import re

_HEX_PATTERN = re.compile(r"[0-9A-F]+")
MAX_EPC_LENGTH = 256


def normalize_epc(value: str) -> str:
    normalized = value.strip().upper()
    if not normalized:
        raise ValueError("EPC must not be empty")
    if len(normalized) > MAX_EPC_LENGTH:
        raise ValueError(f"EPC must contain at most {MAX_EPC_LENGTH} characters")
    if not _HEX_PATTERN.fullmatch(normalized):
        raise ValueError("EPC must contain only hexadecimal characters (0-9, A-F)")
    return normalized
