from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import require_admin, require_any_authenticated
from app.db.session import get_db
from app.models.analysis import AuditLog
from app.models.user import User
from app.schemas.compliance import AuditLogOut, AuditVerifyOut
from app.services.audit.hash_chain import verify_audit_chain

router = APIRouter(prefix="/audit")


@router.get("", response_model=dict)
def list_audit_logs(
    action: Optional[str] = None,
    entity_type: Optional[str] = None,
    actor_type: Optional[str] = None,
    q: Optional[str] = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _: User = Depends(require_any_authenticated),
) -> dict:
    stmt = select(AuditLog)
    count_stmt = select(func.count(AuditLog.id))

    filters = []
    if action:
        filters.append(AuditLog.action == action)
    if entity_type:
        filters.append(AuditLog.entity_type == entity_type)
    if actor_type:
        filters.append(AuditLog.actor_type == actor_type)
    if q:
        like = f"%{q}%"
        filters.append(
            or_(
                AuditLog.action.ilike(like),
                AuditLog.entity_type.ilike(like),
                AuditLog.entity_id.ilike(like),
                AuditLog.hash.ilike(like),
            )
        )

    for flt in filters:
        stmt = stmt.where(flt)
        count_stmt = count_stmt.where(flt)

    total = db.scalar(count_stmt) or 0
    rows = list(
        db.scalars(stmt.order_by(AuditLog.seq.desc()).offset(offset).limit(limit)).all()
    )
    items = [AuditLogOut.model_validate(r).model_dump() for r in rows]
    return {"total": total, "limit": limit, "offset": offset, "items": items}


@router.get("/verify", response_model=AuditVerifyOut)
def verify_chain(
    db: Session = Depends(get_db),
    _: User = Depends(require_any_authenticated),
) -> dict:
    return verify_audit_chain(db)


@router.post("/simulate-tamper", response_model=dict)
def simulate_tamper(
    seq: Optional[int] = Query(None, description="Target seq to alter; defaults to earliest record"),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> dict:
    """Dev-only demo endpoint altering one audit record payload to demonstrate chain-break detection."""
    settings = get_settings()
    if settings.APP_ENV.lower() not in {"development", "dev", "test"}:
        raise HTTPException(
            status_code=403,
            detail="Tamper simulation is disabled outside development mode.",
        )

    stmt = select(AuditLog).order_by(AuditLog.seq.asc()).limit(1)
    if seq is not None:
        stmt = select(AuditLog).where(AuditLog.seq == seq)
    target = db.scalar(stmt)
    if not target:
        raise HTTPException(status_code=404, detail="No audit log record found to tamper")

    tampered_payload = dict(target.payload or {})
    tampered_payload["_tampered_demo"] = "UNAUTHORIZED_EDIT"
    target.payload = tampered_payload
    db.commit()
    return {
        "tampered_seq": target.seq,
        "message": f"Altered audit record seq={target.seq} payload without recomputing hash chain.",
    }
