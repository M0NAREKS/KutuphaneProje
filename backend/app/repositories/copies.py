"""book_copies tablosu için SQL erişimi.

is_borrowed saklanmaz; aktif ödünç kaydından (returned_at IS NULL) türetilir.
"""

import sqlite3

_COPY_SELECT = """
    SELECT c.id, c.book_id, b.title, b.author, b.isbn, c.barcode, c.rfid_epc,
           EXISTS (
               SELECT 1 FROM loans l WHERE l.copy_id = c.id AND l.returned_at IS NULL
           ) AS is_borrowed
    FROM book_copies c
    JOIN books b ON b.id = c.book_id
"""


def list_copies(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(f"{_COPY_SELECT} ORDER BY c.id").fetchall()


def get_copy(conn: sqlite3.Connection, copy_id: int) -> sqlite3.Row | None:
    return conn.execute(f"{_COPY_SELECT} WHERE c.id = ?", (copy_id,)).fetchone()


def get_copy_by_barcode(conn: sqlite3.Connection, barcode: str) -> sqlite3.Row | None:
    return conn.execute(f"{_COPY_SELECT} WHERE c.barcode = ?", (barcode,)).fetchone()


def get_copy_by_epc(conn: sqlite3.Connection, rfid_epc: str) -> sqlite3.Row | None:
    return conn.execute(f"{_COPY_SELECT} WHERE c.rfid_epc = ?", (rfid_epc,)).fetchone()


def get_copies_by_epcs(conn: sqlite3.Connection, epcs: list[str]) -> dict[str, sqlite3.Row]:
    placeholders = ", ".join("?" for _ in epcs)
    rows = conn.execute(f"{_COPY_SELECT} WHERE c.rfid_epc IN ({placeholders})", epcs)
    return {row["rfid_epc"]: row for row in rows}


def insert_copy(conn: sqlite3.Connection, book_id: int, barcode: str) -> int:
    cursor = conn.execute(
        "INSERT INTO book_copies (book_id, barcode, rfid_epc) VALUES (?, ?, NULL)", (book_id, barcode)
    )
    return int(cursor.lastrowid)


def update_copy_rfid(conn: sqlite3.Connection, copy_id: int, rfid_epc: str) -> None:
    conn.execute("UPDATE book_copies SET rfid_epc = ? WHERE id = ?", (rfid_epc, copy_id))
