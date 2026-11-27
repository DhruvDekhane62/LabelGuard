import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import require_any_authenticated, require_reviewer_or_admin
from app.db.session import get_db
from app.models.compliance import Finding
from app.models.label import LabelVersion
from app.models.user import User
from app.schemas.compliance import FindingOut, FindingPatch
from app.services.audit.hash_chain import append_audit_log
from app.services.rules.runner import enrich_findings, validate_label_version

router = APIRouter()


@router.post("/label-versions/{version_id}/validate", response_model=list[FindingOut])
def validate_version(
    version_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_reviewer_or_admin),
) -> list[dict]:
    try:
        findings = validate_label_version(db, version_id, actor_id=str(current_user.id))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return enrich_findings(db, findings)


@router.get("/label-versions/{version_id}/findings", response_model=list[FindingOut])
def list_version_findings(
    version_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_any_authenticated),
) -> list[dict]:
    lv = db.get(LabelVersion, version_id)
    if not lv:
        raise HTTPException(status_code=404, detail="LabelVersion not found")
    rows = list(
        db.scalars(
            select(Finding)
            .where(Finding.label_version_id == version_id)
            .order_by(Finding.created_at.asc())
        ).all()
    )
    return enrich_findings(db, rows)


@router.patch("/findings/{finding_id}", response_model=FindingOut)
def update_finding_status(
    finding_id: uuid.UUID,
    payload: FindingPatch,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_reviewer_or_admin),
) -> dict:
    finding = db.get(Finding, finding_id)
    if not finding:
        raise HTTPException(status_code=404, detail="Finding not found")

    lv = db.get(LabelVersion, finding.label_version_id)
    if lv and lv.state == "Released":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot modify findings on a Released (locked) label version.",
        )

    old_status = finding.status
    finding.status = payload.status
    append_audit_log(
        db,
        actor_type="user",
        actor_id=str(current_user.id),
        action="update_finding_status",
        entity_type="finding",
        entity_id=str(finding.id),
        payload={
            "rule_id": finding.rule_id,
            "from_status": old_status,
            "to_status": payload.status,
            "comment": payload.comment,
        },
    )
    db.commit()
    db.refresh(finding)
    return enrich_findings(db, [finding])[0]
