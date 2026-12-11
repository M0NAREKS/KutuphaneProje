"""Ödünç alma ve iade iş kuralları.

- borrow: üye veya kopya yoksa 404, pasif üye 400, aktif ödünç varsa 409.
  borrowed_at = işlem anı (UTC), due_at = +14 gün, returned_at = null.
- return: kopya yoksa 404, aktif ödünç yoksa 409; aktif kaydın returned_at'i doldurulur.

Kontroller ve yazma aynı transaction içindedir (BEGIN IMMEDIATE). Eşzamanlı iki istek yine de
aynı kopyaya ulaşırsa veritabanındaki one_active_loan index'i ikinciyi reddeder; bu da 409 olur.
Kopyanın ödünç durumu ayrıca saklanmaz; bu kayıtlardan türetilir, bu yüzden değişiklik
bir sonraki kapı sorgusuna anında yansır.
"""

import sqlite3
from datetime import datetime, timedelta

from backend.app.config import LOAN_PERIOD_DAYS
from backend.app.database import transaction
from backend.app.errors import BusinessRuleError, ConflictError, NotFoundError
from backend.app.repositories import copies as copies_repo
from backend.app.repositories import loans as loans_repo
from backend.app.repositories import members as members_repo
from backend.app.schemas.loans import Loan, LoanListItem
from backend.app.time_utils import to_iso


def list_loans(conn: sqlite3.Connection) -> list[LoanListItem]:
    return [LoanListItem.model_validate(dict(row)) for row in loans_repo.list_loans(conn)]


def borrow(conn: sqlite3.Connection, member_id: int, copy_id: int, now: datetime) -> Loan:
    try:
        with transaction(conn):
            member = members_repo.get_member(conn, member_id)
            if member is None:
                raise NotFoundError("Member not found")
            if copies_repo.get_copy(conn, copy_id) is None:
                raise NotFoundError("Copy not found")
            if not member["is_active"]:
                raise BusinessRuleError("Member is not active")
            if loans_repo.get_active_loan(conn, copy_id) is not None:
                raise ConflictError("Copy is already borrowed")
            loan_id = loans_repo.insert_loan(
                conn,
                member_id=member_id,
                copy_id=copy_id,
                borrowed_at=to_iso(now),
                due_at=to_iso(now + timedelta(days=LOAN_PERIOD_DAYS)),
            )
            row = loans_repo.get_loan(conn, loan_id)
    except sqlite3.IntegrityError as error:
        # one_active_loan ihlali: aynı kopya için başka bir aktif ödünç oluşmuş.
        raise ConflictError("Copy is already borrowed") from error
    return Loan.model_validate(dict(row))


def return_copy(conn: sqlite3.Connection, copy_id: int, now: datetime) -> Loan:
    with transaction(conn):
        if copies_repo.get_copy(conn, copy_id) is None:
            raise NotFoundError("Copy not found")
        active = loans_repo.get_active_loan(conn, copy_id)
        if active is None:
            raise ConflictError("Copy has no active loan")
        loans_repo.mark_returned(conn, active["id"], to_iso(now))
        row = loans_repo.get_loan(conn, active["id"])
    return Loan.model_validate(dict(row))
