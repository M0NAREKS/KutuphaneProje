"""Aşama 1: UTC zaman yardımcıları testleri."""

from datetime import UTC, datetime, timedelta, timezone

import pytest

from backend.app.time_utils import parse_iso, to_iso, utc_now


def test_to_iso_formats_utc_with_z_suffix() -> None:
    value = datetime(2026, 12, 1, 15, 0, 0, tzinfo=UTC)

    assert to_iso(value) == "2026-12-01T15:00:00Z"


def test_to_iso_converts_other_offsets_to_utc() -> None:
    istanbul = timezone(timedelta(hours=3))
    value = datetime(2026, 12, 1, 18, 0, 0, tzinfo=istanbul)

    assert to_iso(value) == "2026-12-01T15:00:00Z"


def test_to_iso_drops_microseconds() -> None:
    value = datetime(2026, 12, 1, 15, 0, 0, 999999, tzinfo=UTC)

    assert to_iso(value) == "2026-12-01T15:00:00Z"


def test_to_iso_rejects_naive_datetime() -> None:
    with pytest.raises(ValueError):
        to_iso(datetime(2026, 12, 1, 15, 0, 0))


def test_parse_iso_round_trip() -> None:
    parsed = parse_iso("2026-12-01T15:00:00Z")

    assert parsed == datetime(2026, 12, 1, 15, 0, 0, tzinfo=UTC)
    assert to_iso(parsed) == "2026-12-01T15:00:00Z"


def test_parse_iso_rejects_naive_text() -> None:
    with pytest.raises(ValueError):
        parse_iso("2026-12-01T15:00:00")


def test_utc_now_is_aware_utc_without_microseconds() -> None:
    now = utc_now()

    assert now.utcoffset() == timedelta(0)
    assert now.microsecond == 0
