"""Kitap ve fiziksel kopya uçları (görevli, yalnız loopback)."""

from fastapi import APIRouter, status

from backend.app.dependencies import DbConnection
from backend.app.schemas.books import Book, BookCreate, BookUpdate, Copy, CopyCreate, CopyRfidUpdate
from backend.app.schemas.common import SQLiteId
from backend.app.services import book_service

books_router = APIRouter(prefix="/books", tags=["books"])
copies_router = APIRouter(prefix="/copies", tags=["copies"])


@books_router.get("", response_model=list[Book])
def list_books(conn: DbConnection) -> list[Book]:
    return book_service.list_books(conn)


@books_router.post("", response_model=Book, status_code=status.HTTP_201_CREATED)
def create_book(data: BookCreate, conn: DbConnection) -> Book:
    return book_service.create_book(conn, data)


@books_router.patch("/{book_id}", response_model=Book)
def update_book(book_id: SQLiteId, data: BookUpdate, conn: DbConnection) -> Book:
    return book_service.update_book(conn, book_id, data.model_dump(exclude_unset=True))


@copies_router.get("", response_model=list[Copy])
def list_copies(conn: DbConnection) -> list[Copy]:
    return book_service.list_copies(conn)


@copies_router.post("", response_model=Copy, status_code=status.HTTP_201_CREATED)
def create_copy(data: CopyCreate, conn: DbConnection) -> Copy:
    return book_service.create_copy(conn, data.book_id, data.barcode)


@copies_router.get("/by-barcode", response_model=Copy)
@copies_router.get("/by-barcode/{barcode:path}", response_model=Copy)
def get_copy_by_barcode(barcode: str, conn: DbConnection) -> Copy:
    return book_service.get_copy_by_barcode(conn, barcode)


@copies_router.patch("/{copy_id}/rfid", response_model=Copy)
def bind_rfid(copy_id: SQLiteId, data: CopyRfidUpdate, conn: DbConnection) -> Copy:
    return book_service.bind_rfid(conn, copy_id, data.rfid_epc)
