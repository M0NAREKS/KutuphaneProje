"""Dashboard sayıları için SQL erişimi."""

import sqlite3


def count_copies(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COUNT(*) FROM book_copies").fetchone()[0]


def count_active_loans(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COUNT(*) FROM loans WHERE returned_at IS NULL").fetchone()[0]


def count_active_members(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COUNT(*) FROM members WHERE is_active = 1").fetchone()[0]


def count_events_by_decision(conn: sqlite3.Connection, decision: str) -> int:
    return conn.execute("SELECT COUNT(*) FROM gate_events WHERE decision = ?", (decision,)).fetchone()[0]
