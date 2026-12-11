"""Şemalarda ortak kullanılan tipler ve doğrulayıcılar."""

from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

# Baştaki/sondaki boşluklar atılır; sonuç boş olamaz.
NonEmptyStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
SQLiteId = Annotated[int, Field(ge=-(2**63), le=2**63 - 1)]


def blank_to_none(value: str | None) -> str | None:
    """Boş veya yalnız boşluktan oluşan metni null'a çevirir (ör. boş ISBN)."""
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def reject_explicit_nulls(model: BaseModel, field_names: tuple[str, ...]) -> None:
    """PATCH gövdesinde gönderilmiş ama null olan zorunlu alanları reddeder."""
    for name in field_names:
        if name in model.model_fields_set and getattr(model, name) is None:
            raise ValueError(f"{name} must not be null")
