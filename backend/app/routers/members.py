"""Üye uçları (görevli, yalnız loopback). v0.1'de silme ucu yoktur."""

from fastapi import APIRouter, status

from backend.app.dependencies import DbConnection
from backend.app.schemas.common import SQLiteId
from backend.app.schemas.members import Member, MemberCreate, MemberUpdate
from backend.app.services import member_service

router = APIRouter(prefix="/members", tags=["members"])


@router.get("", response_model=list[Member])
def list_members(conn: DbConnection) -> list[Member]:
    return member_service.list_members(conn)


@router.post("", response_model=Member, status_code=status.HTTP_201_CREATED)
def create_member(data: MemberCreate, conn: DbConnection) -> Member:
    return member_service.create_member(conn, data)


@router.patch("/{member_id}", response_model=Member)
def update_member(member_id: SQLiteId, data: MemberUpdate, conn: DbConnection) -> Member:
    return member_service.update_member(conn, member_id, data.model_dump(exclude_unset=True))


@router.get("/by-card", response_model=Member)
@router.get("/by-card/{card_uid:path}", response_model=Member)
def get_member_by_card(card_uid: str, conn: DbConnection) -> Member:
    return member_service.get_member_by_card(conn, card_uid)
