"""UTC zaman yardımcıları.

Tüm zaman damgaları veritabanında ve API'de ISO 8601 UTC metni olarak, saniye hassasiyetinde
ve `Z` sonekiyle tutulur: "2026-12-01T15:00:00Z".
"""

from datetime import UTC, datetime

ISO_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def utc_now() -> datetime:
    """Şu anki UTC zamanı (mikrosaniyesiz)."""
    return datetime.now(UTC).replace(microsecond=0)


def to_iso(value: datetime) -> str:
    """Saat dilimi bilgisi olan bir zamanı UTC ISO 8601 metnine çevirir."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Datetime must be timezone-aware")
    return value.astimezone(UTC).strftime(ISO_FORMAT)


def parse_iso(value: str) -> datetime:
    """ISO 8601 metnini UTC datetime'a çevirir. Saat dilimi içermeyen metni reddeder."""
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("Timestamp must include a timezone (e.g. 'Z')")
    return parsed.astimezone(UTC)
