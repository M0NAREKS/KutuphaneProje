"""Üye iş kuralları: kart kodu trim edilir ve benzersiz olmalıdır. v0.1'de silme yoktur."""

import sqlite3
from typing import Any

from backend.app.database import transaction
from backend.app.errors import ConflictError, NotFoundError
from backend.app.repositories import members as members_repo
from backend.app.schemas.members import Member, MemberCreate


def list_members(conn: sqlite3.Connection) -> list[Member]:
    return [Member.model_validate(dict(row)) for row in members_repo.list_members(conn)]


def get_member_by_card(conn: sqlite3.Connection, card_uid: str) -> Member:
    row = members_repo.get_member_by_card(conn, card_uid.strip())
    if row is None:
        raise NotFoundError("Member not found")
    return Member.model_validate(dict(row))


def create_member(conn: sqlite3.Connection, data: MemberCreate) -> Member:
    with transaction(conn):
        if members_repo.get_member_by_card(conn, data.card_uid) is not None:
            raise ConflictError("Card UID is already in use")
        member_id = members_repo.insert_member(conn, data.full_name, data.card_uid, data.is_active)
        row = members_repo.get_member(conn, member_id)
    return Member.model_validate(dict(row))


def update_member(conn: sqlite3.Connection, member_id: int, changes: dict[str, Any]) -> Member:
    with transaction(conn):
        if members_repo.get_member(conn, member_id) is None:
            raise NotFoundError("Member not found")
        if "card_uid" in changes:
            owner = members_repo.get_member_by_card(conn, changes["card_uid"])
            if owner is not None and owner["id"] != member_id:
                raise ConflictError("Card UID is already in use")
        members_repo.update_member(conn, member_id, changes)
        row = members_repo.get_member(conn, member_id)
    return Member.model_validate(dict(row))
