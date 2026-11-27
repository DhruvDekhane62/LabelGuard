import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import require_any_authenticated, require_reviewer_or_admin
from app.db.session import get_db
from app.models.compliance import Approval
from app.models.label import LabelVersion
from app.models.user import User
from app.schemas.compliance import ApprovalOut, TransitionRequest
from app.schemas.label import LabelVersionOut
from app.services.audit.hash_chain import append_audit_log
from app.services.workflow.state_machine import (
    IllegalTransitionError,
    apply_workflow_transition,
)

router = APIRouter()


@router.post("/label-versions/{version_id}/transition", response_model=LabelVersionOut)
def transition_label_version(
    version_id: uuid.UUID,
    payload: TransitionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_reviewer_or_admin),
) -> LabelVersion:
    lv = db.get(LabelVersion, version_id)
    if not lv:
        raise HTTPException(status_code=404, detail="LabelVersion not found")

    try:
        res = apply_workflow_transition(
            current_state=lv.state,
            action=payload.action,
            current_escalated=lv.escalated,
        )
    except IllegalTransitionError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    lv.state = res.to_state
    lv.escalated = res.escalated

    approval = Approval(
        label_version_id=lv.id,
        from_state=res.from_state,
        to_state="Escalated" if payload.action.lower() == "escalate" else res.to_state,
        actor_id=current_user.id,
        comment=payload.comment,
    )
    db.add(approval)
    append_audit_log(
        db,
        actor_type="user",
        actor_id=str(current_user.id),
        action=f"workflow_{payload.action.lower()}",
        entity_type="label_version",
        entity_id=str(lv.id),
        payload={
            "from_state": res.from_state,
            "to_state": approval.to_state,
            "escalated": res.escalated,
            "comment": payload.comment,
        },
    )
    db.commit()
    db.refresh(lv)
    return lv


@router.get("/label-versions/{version_id}/approvals", response_model=list[ApprovalOut])
def list_version_approvals(
    version_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_any_authenticated),
) -> list[ApprovalOut]:
    lv = db.get(LabelVersion, version_id)
    if not lv:
        raise HTTPException(status_code=404, detail="LabelVersion not found")
    rows = db.scalars(
        select(Approval)
        .where(Approval.label_version_id == version_id)
        .order_by(Approval.created_at.asc())
    ).all()
    out: list[ApprovalOut] = []
    for row in rows:
        actor = db.get(User, row.actor_id)
        out.append(
            ApprovalOut(
                id=row.id,
                label_version_id=row.label_version_id,
                from_state=row.from_state,
                to_state=row.to_state,
                actor_id=row.actor_id,
                actor_name=actor.name if actor else None,
                comment=row.comment,
                created_at=row.created_at,
            )
        )
    return out
