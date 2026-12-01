"""loans tablosu için SQL erişimi."""

import sqlite3


def has_active_loan(conn: sqlite3.Connection, copy_id: int) -> bool:
    row = conn.execute(
        "SELECT 1 FROM loans WHERE copy_id = ? AND returned_at IS NULL", (copy_id,)
    ).fetchone()
    return row is not None
