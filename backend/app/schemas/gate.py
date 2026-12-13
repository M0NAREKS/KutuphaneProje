"""Kapı (gate) şemaları: doğrulama isteği/cevabı ve olay kaydı (docs/api-contract.md bölüm 6)."""

from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, BaseModel, Field, StringConstraints, field_validator, model_validator

from backend.app.epc import MAX_EPC_LENGTH, normalize_epc
from backend.app.schemas.common import NonEmptyStr

# Kanonik UUID biçimi (8-4-4-4-12 onaltılık, tireli). Büyük/küçük harf kabul edilir.
UUID_PATTERN = r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
UuidStr = Annotated[str, StringConstraints(pattern=UUID_PATTERN)]
EventEpc = Annotated[str, StringConstraints(max_length=MAX_EPC_LENGTH)]
MAX_TAGS_PER_BATCH = 256

TagDecision = Literal["ALLOW", "DENY", "REVIEW"]
TagReason = Literal["ACTIVE_LOAN", "NOT_BORROWED", "UNKNOWN_TAG"]
EventDecision = Literal["ALLOW", "DENY", "REVIEW", "ERROR"]
ERROR_REASONS = ("API_UNAVAILABLE", "INVALID_RESPONSE")


class VerifyRequest(BaseModel):
    device_id: NonEmptyStr
    request_id: UuidStr
    rfid_tags: list[str] = Field(min_length=1, max_length=MAX_TAGS_PER_BATCH)

    @field_validator("rfid_tags")
    @classmethod
    def _normalize_tags(cls, tags: list[str]) -> list[str]:
        # Tek bir geçersiz EPC tüm isteği reddeder (422). Tekilleştirme serviste yapılır.
        return [normalize_epc(tag) for tag in tags]


class GateResult(BaseModel):
    rfid_epc: str
    copy_id: int | None
    book_title: str | None
    decision: TagDecision
    reason: TagReason


class VerifyResponse(BaseModel):
    request_id: str
    decision: TagDecision
    allowed: bool
    results: list[GateResult]


class GateEventCreate(BaseModel):
    """Pi'nin uyguladığı kontrol sonucu. Sunucu kararı yeniden hesaplamaz, olduğu gibi kaydeder."""

    event_id: UuidStr
    device_id: NonEmptyStr
    rfid_tags: list[EventEpc] = Field(max_length=MAX_TAGS_PER_BATCH)
    decision: EventDecision
    reason: str | None = None
    results: list[GateResult] = Field(max_length=MAX_TAGS_PER_BATCH)
    observed_at: AwareDatetime

    @model_validator(mode="after")
    def _check_decision_rules(self) -> Self:
        if self.decision == "ERROR":
            if self.results:
                raise ValueError("ERROR events must have empty results")
            if self.reason not in ERROR_REASONS:
                raise ValueError(f"ERROR events must have reason {' or '.join(ERROR_REASONS)}")
        else:
            if self.reason is not None:
                raise ValueError("reason must be null for ALLOW, DENY and REVIEW events")
            if not self.rfid_tags:
                raise ValueError("rfid_tags must not be empty for ALLOW, DENY and REVIEW events")
            if not self.results:
                raise ValueError("results must not be empty for ALLOW, DENY and REVIEW events")
        return self


class SaveEventResponse(BaseModel):
    saved: bool
    duplicate: bool


class GateEvent(BaseModel):
    event_id: str
    device_id: str
    rfid_tags: list[str]
    decision: EventDecision
    reason: str | None
    results: list[GateResult]
    observed_at: str
    received_at: str
