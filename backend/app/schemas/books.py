"""Kitap ve fiziksel kopya şemaları."""

from typing import Self

from pydantic import BaseModel, field_validator, model_validator

from backend.app.epc import normalize_epc
from backend.app.schemas.common import NonEmptyStr, SQLiteId, blank_to_none, reject_explicit_nulls


class BookCreate(BaseModel):
    title: NonEmptyStr
    author: NonEmptyStr
    isbn: str | None = None

    @field_validator("isbn")
    @classmethod
    def _normalize_isbn(cls, value: str | None) -> str | None:
        return blank_to_none(value)


class BookUpdate(BaseModel):
    """Yalnız gönderilen alanlar değişir. isbn null gönderilerek temizlenebilir."""

    title: NonEmptyStr | None = None
    author: NonEmptyStr | None = None
    isbn: str | None = None

    @field_validator("isbn")
    @classmethod
    def _normalize_isbn(cls, value: str | None) -> str | None:
        return blank_to_none(value)

    @model_validator(mode="after")
    def _required_fields_not_null(self) -> Self:
        reject_explicit_nulls(self, ("title", "author"))
        return self


class Book(BaseModel):
    id: int
    title: str
    author: str
    isbn: str | None


class CopyCreate(BaseModel):
    book_id: SQLiteId
    barcode: NonEmptyStr


class CopyRfidUpdate(BaseModel):
    """v0.1'de eşleme kaldırma (null) desteklenmez; rfid_epc zorunludur."""

    rfid_epc: str

    @field_validator("rfid_epc")
    @classmethod
    def _normalize(cls, value: str) -> str:
        return normalize_epc(value)


class Copy(BaseModel):
    id: int
    book_id: int
    title: str
    author: str
    isbn: str | None
    barcode: str
    rfid_epc: str | None
    is_borrowed: bool
