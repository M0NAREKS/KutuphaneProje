"""Üye şemaları."""

from typing import Self

from pydantic import BaseModel, StrictBool, model_validator

from backend.app.schemas.common import NonEmptyStr, reject_explicit_nulls


class MemberCreate(BaseModel):
    full_name: NonEmptyStr
    card_uid: NonEmptyStr  # trim edilir
    is_active: StrictBool  # yalnız gerçek JSON boolean (1 veya "true" kabul edilmez)


class MemberUpdate(BaseModel):
    """Yalnız gönderilen alanlar değişir; hiçbiri null olamaz."""

    full_name: NonEmptyStr | None = None
    card_uid: NonEmptyStr | None = None
    is_active: StrictBool | None = None

    @model_validator(mode="after")
    def _fields_not_null(self) -> Self:
        reject_explicit_nulls(self, ("full_name", "card_uid", "is_active"))
        return self


class Member(BaseModel):
    id: int
    full_name: str
    card_uid: str
    is_active: bool
