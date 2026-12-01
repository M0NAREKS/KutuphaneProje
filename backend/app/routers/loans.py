"""Ödünç alma, iade ve ödünç listesi uçları (görevli, yalnız loopback)."""

from fastapi import APIRouter, status

from backend.app.dependencies import DbConnection, Now
from backend.app.schemas.loans import BorrowRequest, Loan, LoanListItem, ReturnRequest
from backend.app.services import loan_service

router = APIRouter(prefix="/loans", tags=["loans"])


@router.get("", response_model=list[LoanListItem])
def list_loans(conn: DbConnection) -> list[LoanListItem]:
    return loan_service.list_loans(conn)


@router.post("/borrow", response_model=Loan, status_code=status.HTTP_201_CREATED)
def borrow(data: BorrowRequest, conn: DbConnection, now: Now) -> Loan:
    return loan_service.borrow(conn, member_id=data.member_id, copy_id=data.copy_id, now=now)


@router.post("/return", response_model=Loan)
def return_copy(data: ReturnRequest, conn: DbConnection, now: Now) -> Loan:
    return loan_service.return_copy(conn, copy_id=data.copy_id, now=now)
