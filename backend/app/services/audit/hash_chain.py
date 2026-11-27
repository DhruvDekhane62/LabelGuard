"""Tamper-evident SHA-256 hash-chained audit log service."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models.analysis import AuditLog

GENESIS_HASH = "0" * 64
AUDIT_ADVISORY_LOCK_ID = 948271


def canonical_json(data: dict[str, Any]) -> str:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def _normalize_timestamp(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.isoformat()


def build_hash_payload(
    actor_type: str,
    actor_id: str | None,
    action: str,
    entity_type: str,
    entity_id: str | None,
    payload: dict[str, Any],
    created_at: datetime,
) -> dict[str, Any]:
    return {
        "actor_type": actor_type,
        "actor_id": actor_id,
        "action": action,
        "entity_type": entity_type,
        "entity_id": entity_id,
        "payload": payload or {},
        "created_at": _normalize_timestamp(created_at),
    }


def compute_record_hash(prev_hash: str, record_without_hash: dict[str, Any]) -> str:
    material = f"{prev_hash}{canonical_json(record_without_hash)}".encode("utf-8")
    return hashlib.sha256(material).hexdigest()


def append_audit_log(
    db: Session,
    *,
    actor_type: str,
    actor_id: str | None,
    action: str,
    entity_type: str,
    entity_id: str | None = None,
    payload: dict[str, Any] | None = None,
    commit: bool = False,
) -> AuditLog:
    """Append a hash-chained audit record using a Postgres advisory transaction lock."""
    if db.bind and db.bind.dialect.name == "postgresql":
        db.execute(text(f"SELECT pg_advisory_xact_lock({AUDIT_ADVISORY_LOCK_ID})"))

    last_row = db.scalar(select(AuditLog).order_by(AuditLog.seq.desc()).limit(1))
    prev_hash = last_row.hash if last_row else GENESIS_HASH

    now = datetime.now(timezone.utc)
    clean_payload = json.loads(json.dumps(payload or {}, sort_keys=True, default=str))
    record_body = build_hash_payload(
        actor_type=actor_type,
        actor_id=str(actor_id) if actor_id is not None else None,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        payload=clean_payload,
        created_at=now,
    )
    record_hash = compute_record_hash(prev_hash, record_body)

    entry = AuditLog(
        actor_type=actor_type,
        actor_id=str(actor_id) if actor_id is not None else None,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        payload=clean_payload,
        prev_hash=prev_hash,
        hash=record_hash,
        created_at=now,
    )
    db.add(entry)
    db.flush()
    if commit:
        db.commit()
        db.refresh(entry)
    return entry


def verify_audit_chain(db: Session) -> dict[str, Any]:
    """Re-walk the audit chain in seq order and verify prev_hash + SHA-256 integrity."""
    rows = list(db.scalars(select(AuditLog).order_by(AuditLog.seq.asc())).all())
    expected_prev = GENESIS_HASH

    for row in rows:
        if row.prev_hash != expected_prev:
            return {
                "valid": False,
                "total_records": len(rows),
                "broken_at_seq": row.seq,
                "details": f"prev_hash mismatch at seq={row.seq}",
            }
        body = build_hash_payload(
            actor_type=row.actor_type,
            actor_id=row.actor_id,
            action=row.action,
            entity_type=row.entity_type,
            entity_id=row.entity_id,
            payload=row.payload or {},
            created_at=row.created_at,
        )
        expected_hash = compute_record_hash(row.prev_hash, body)
        if row.hash != expected_hash:
            return {
                "valid": False,
                "total_records": len(rows),
                "broken_at_seq": row.seq,
                "details": f"SHA-256 hash mismatch at seq={row.seq} (record modified)",
            }
        expected_prev = row.hash

    return {
        "valid": True,
        "total_records": len(rows),
        "broken_at_seq": None,
        "details": "All records verified against SHA-256 hash chain.",
    }
