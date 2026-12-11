"""gate_events tablosu için SQL erişimi.

Zaman damgaları "YYYY-MM-DDTHH:MM:SSZ" biçiminde saklandığından metin karşılaştırması
kronolojik sırayla aynıdır; tarih filtresi doğrudan SQL'de yapılabilir.
"""

import sqlite3

_EVENT_COLUMNS = (
    "event_id, device_id, tags_json, results_json, decision, reason, observed_at, received_at"
)


def get_event(conn: sqlite3.Connection, event_id: str) -> sqlite3.Row | None:
    return conn.execute(f"SELECT {_EVENT_COLUMNS} FROM gate_events WHERE event_id = ?", (event_id,)).fetchone()


def insert_event(
    conn: sqlite3.Connection,
    *,
    event_id: str,
    device_id: str,
    tags_json: str,
    results_json: str,
    decision: str,
    reason: str | None,
    observed_at: str,
    received_at: str,
) -> None:
    conn.execute(
        f"INSERT INTO gate_events ({_EVENT_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (event_id, device_id, tags_json, results_json, decision, reason, observed_at, received_at),
    )


def list_events(
    conn: sqlite3.Connection,
    *,
    limit: int,
    decision: str | None = None,
    observed_from: str | None = None,
    observed_to: str | None = None,
) -> list[sqlite3.Row]:
    conditions: list[str] = []
    params: list[object] = []
    if decision is not None:
        conditions.append("decision = ?")
        params.append(decision)
    if observed_from is not None:
        conditions.append("observed_at >= ?")
        params.append(observed_from)
    if observed_to is not None:
        conditions.append("observed_at <= ?")
        params.append(observed_to)
    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    return conn.execute(
        f"SELECT {_EVENT_COLUMNS} FROM gate_events {where} "
        "ORDER BY observed_at DESC, received_at DESC, event_id DESC LIMIT ?",
        [*params, limit],
    ).fetchall()
