"""members tablosu için SQL erişimi."""

import sqlite3
from typing import Any

UPDATABLE_COLUMNS = ("full_name", "card_uid", "is_active")

_MEMBER_SELECT = "SELECT id, full_name, card_uid, is_active FROM members"


def list_members(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(f"{_MEMBER_SELECT} ORDER BY id").fetchall()


def get_member(conn: sqlite3.Connection, member_id: int) -> sqlite3.Row | None:
    return conn.execute(f"{_MEMBER_SELECT} WHERE id = ?", (member_id,)).fetchone()


def get_member_by_card(conn: sqlite3.Connection, card_uid: str) -> sqlite3.Row | None:
    return conn.execute(f"{_MEMBER_SELECT} WHERE card_uid = ?", (card_uid,)).fetchone()


def insert_member(conn: sqlite3.Connection, full_name: str, card_uid: str, is_active: bool) -> int:
    cursor = conn.execute(
        "INSERT INTO members (full_name, card_uid, is_active) VALUES (?, ?, ?)",
        (full_name, card_uid, int(is_active)),
    )
    return int(cursor.lastrowid)


def update_member(conn: sqlite3.Connection, member_id: int, changes: dict[str, Any]) -> None:
    columns = [column for column in UPDATABLE_COLUMNS if column in changes]
    if not columns:
        return
    assignments = ", ".join(f"{column} = ?" for column in columns)
    values = [int(changes[c]) if c == "is_active" else changes[c] for c in columns]
    conn.execute(f"UPDATE members SET {assignments} WHERE id = ?", [*values, member_id])
