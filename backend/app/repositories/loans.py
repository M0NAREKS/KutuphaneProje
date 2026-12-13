"""loans tablosu için SQL erişimi.

Aktif ödünç = returned_at IS NULL. Son iade tarihi geçmiş olsa bile kayıt aktiftir.
"""

import sqlite3

_LOAN_COLUMNS = "id, member_id, copy_id, borrowed_at, due_at, returned_at"


def has_active_loan(conn: sqlite3.Connection, copy_id: int) -> bool:
    return get_active_loan(conn, copy_id) is not None


def get_active_loan(conn: sqlite3.Connection, copy_id: int) -> sqlite3.Row | None:
    return conn.execute(
        f"SELECT {_LOAN_COLUMNS} FROM loans WHERE copy_id = ? AND returned_at IS NULL", (copy_id,)
    ).fetchone()


def get_loan(conn: sqlite3.Connection, loan_id: int) -> sqlite3.Row | None:
    return conn.execute(f"SELECT {_LOAN_COLUMNS} FROM loans WHERE id = ?", (loan_id,)).fetchone()


def insert_loan(conn: sqlite3.Connection, member_id: int, copy_id: int, borrowed_at: str, due_at: str) -> int:
    cursor = conn.execute(
        "INSERT INTO loans (member_id, copy_id, borrowed_at, due_at, returned_at) VALUES (?, ?, ?, ?, NULL)",
        (member_id, copy_id, borrowed_at, due_at),
    )
    return int(cursor.lastrowid)


def mark_returned(conn: sqlite3.Connection, loan_id: int, returned_at: str) -> None:
    conn.execute(
        "UPDATE loans SET returned_at = ? WHERE id = ? AND returned_at IS NULL", (returned_at, loan_id)
    )


def list_loans(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """Aktif ve geçmiş tüm kayıtlar, en yeni ödünç önce."""
    return conn.execute(
        """
        SELECT l.id, l.member_id, l.copy_id, l.borrowed_at, l.due_at, l.returned_at,
               m.full_name AS member_name, b.title AS book_title, c.barcode
        FROM loans l
        JOIN members m ON m.id = l.member_id
        JOIN book_copies c ON c.id = l.copy_id
        JOIN books b ON b.id = c.book_id
        ORDER BY l.borrowed_at DESC, l.id DESC
        """
    ).fetchall()
