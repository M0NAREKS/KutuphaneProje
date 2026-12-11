"""Ödünç alma ve iade şemaları."""

from pydantic import BaseModel

from backend.app.schemas.common import SQLiteId


class BorrowRequest(BaseModel):
    member_id: SQLiteId
    copy_id: SQLiteId


class ReturnRequest(BaseModel):
    copy_id: SQLiteId


class Loan(BaseModel):
    id: int
    member_id: int
    copy_id: int
    borrowed_at: str
    due_at: str
    returned_at: str | None


class LoanListItem(Loan):
    """GET /loans satırı: ödünç kaydı + görüntüleme için üye adı, kitap adı ve barkod."""

    member_name: str
    book_title: str
    barcode: str
