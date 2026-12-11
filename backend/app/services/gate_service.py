"""Kapı kararı ve olay kaydı iş kuralları (PDF sayfa 7–9).

verify:
- EPC'ler şemada normalize edilir (trim + büyük harf + hex kontrolü); burada tekilleştirilir.
  Her benzersiz EPC için, istekte ilk görüldüğü sırayla tam bir sonuç döner.
- Etiket kararı: aktif ödünç → ALLOW/ACTIVE_LOAN, kayıtlı ama ödünçte değil → DENY/NOT_BORROWED,
  tanımsız → REVIEW/UNKNOWN_TAG (copy_id ve book_title null).
- Genel karar önceliği DENY > REVIEW > ALLOW; allowed yalnız ALLOW'da true.
- verify kayıt işlemi değildir; veritabanında hiçbir şey değiştirmez.

save_event:
- Aynı event_id + aynı gövde → duplicate (yeni kayıt yok), farklı gövde → 409.
- received_at sunucuda üretilir; karşılaştırmaya dahil edilmez.
"""

import json
import sqlite3
from datetime import datetime

from backend.app.database import transaction
from backend.app.errors import ConflictError
from backend.app.repositories import copies as copies_repo
from backend.app.repositories import gate_events as events_repo
from backend.app.schemas.gate import GateEvent, GateEventCreate, GateResult, VerifyResponse
from backend.app.time_utils import to_iso

DECISION_PRIORITY = ("DENY", "REVIEW", "ALLOW")


def _evaluate_tag(conn: sqlite3.Connection, rfid_epc: str) -> GateResult:
    copy = copies_repo.get_copy_by_epc(conn, rfid_epc)
    if copy is None:
        return GateResult(rfid_epc=rfid_epc, copy_id=None, book_title=None, decision="REVIEW",
                          reason="UNKNOWN_TAG")
    if copy["is_borrowed"]:
        return GateResult(rfid_epc=rfid_epc, copy_id=copy["id"], book_title=copy["title"], decision="ALLOW",
                          reason="ACTIVE_LOAN")
    return GateResult(rfid_epc=rfid_epc, copy_id=copy["id"], book_title=copy["title"], decision="DENY",
                      reason="NOT_BORROWED")


def _overall_decision(results: list[GateResult]) -> str:
    decisions = {result.decision for result in results}
    return next(decision for decision in DECISION_PRIORITY if decision in decisions)


def verify(conn: sqlite3.Connection, request_id: str, rfid_tags: list[str]) -> VerifyResponse:
    if not rfid_tags:
        # Şema boş listeyi zaten reddeder; boş listeye asla izin kararı verilmemesi için ikinci güvence.
        raise ValueError("rfid_tags must not be empty")
    unique_tags = list(dict.fromkeys(rfid_tags))
    # Tüm etiketler aynı anlık görüntü üzerinden değerlendirilir.
    with transaction(conn, read_only=True):
        results = [_evaluate_tag(conn, epc) for epc in unique_tags]
    decision = _overall_decision(results)
    return VerifyResponse(request_id=request_id, decision=decision, allowed=decision == "ALLOW", results=results)


def _to_record(data: GateEventCreate) -> dict[str, object]:
    """Olayı saklanacak (ve karşılaştırılacak) kanonik biçime çevirir."""
    return {
        "event_id": data.event_id.lower(),
        "device_id": data.device_id,
        "tags_json": json.dumps(data.rfid_tags, ensure_ascii=False),
        "results_json": json.dumps([result.model_dump() for result in data.results], ensure_ascii=False),
        "decision": data.decision,
        "reason": data.reason,
        "observed_at": to_iso(data.observed_at),
    }


def save_event(conn: sqlite3.Connection, data: GateEventCreate, now: datetime) -> bool:
    """Olayı kaydeder. Daha önce aynı gövdeyle kaydedilmişse True (duplicate) döner."""
    record = _to_record(data)
    with transaction(conn):
        existing = events_repo.get_event(conn, record["event_id"])
        if existing is not None:
            if all(existing[key] == value for key, value in record.items()):
                return True
            raise ConflictError("An event with this event_id already exists with a different body")
        events_repo.insert_event(conn, **record, received_at=to_iso(now))
    return False


def _from_row(row: sqlite3.Row) -> GateEvent:
    return GateEvent(
        event_id=row["event_id"],
        device_id=row["device_id"],
        rfid_tags=json.loads(row["tags_json"]),
        decision=row["decision"],
        reason=row["reason"],
        results=json.loads(row["results_json"]),
        observed_at=row["observed_at"],
        received_at=row["received_at"],
    )


def list_events(
    conn: sqlite3.Connection,
    *,
    limit: int,
    decision: str | None,
    observed_from: datetime | None,
    observed_to: datetime | None,
) -> list[GateEvent]:
    rows = events_repo.list_events(
        conn,
        limit=limit,
        decision=decision,
        observed_from=to_iso(observed_from) if observed_from else None,
        observed_to=to_iso(observed_to) if observed_to else None,
    )
    return [_from_row(row) for row in rows]
