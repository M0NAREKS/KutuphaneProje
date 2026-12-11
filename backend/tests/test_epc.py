"""Aşama 2: EPC normalleştirme kuralları (docs/api-contract.md bölüm 6.1)."""

import pytest

from backend.app.epc import normalize_epc


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("E20000000000000000000001", "E20000000000000000000001"),
        ("  e20000000000000000000001  ", "E20000000000000000000001"),
        ("\tabcdef\n", "ABCDEF"),
        ("0000000000000000000000AB", "0000000000000000000000AB"),  # baştaki sıfırlar korunur
    ],
)
def test_normalize_epc_trims_and_uppercases(raw: str, expected: str) -> None:
    assert normalize_epc(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["", "   ", "E2000000000000000000000G", "E2 00", "E2-00", "0x1234", "ÇÖ12"],
)
def test_normalize_epc_rejects_empty_or_non_hex(raw: str) -> None:
    with pytest.raises(ValueError):
        normalize_epc(raw)
