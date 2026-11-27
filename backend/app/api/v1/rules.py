import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import require_admin, require_any_authenticated
from app.db.session import get_db
from app.models.compliance import RegulationRule
from app.models.user import User
from app.schemas.rule import RuleCreateRequest, RuleListResponse, RuleOut, RulePatch
from app.services.audit.hash_chain import append_audit_log
from app.services.rules.rule_store import parse_rules_yaml, rule_store

router = APIRouter(prefix="/rules")


@router.get("", response_model=RuleListResponse)
def list_rules(
    regulation: str | None = None,
    active_only: bool = False,
    db: Session = Depends(get_db),
    _: User = Depends(require_any_authenticated),
) -> RuleListResponse:
    stmt = select(RegulationRule).order_by(RegulationRule.rule_id)
    if regulation:
        stmt = stmt.where(RegulationRule.regulation == regulation)
    if active_only:
        stmt = stmt.where(RegulationRule.active.is_(True))
    rows = list(db.scalars(stmt).all())
    if not rows and not regulation and not active_only:
        rule_store.sync_directory_to_db(db)
        rows = list(db.scalars(stmt).all())
    return RuleListResponse(total=len(rows), rules=rows)


@router.post("", response_model=list[RuleOut], status_code=status.HTTP_201_CREATED)
def create_or_update_rule(
    payload: RuleCreateRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> list[RegulationRule]:
    try:
        defs = parse_rules_yaml(payload.yaml_body)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid rule YAML: {exc}") from exc

    saved: list[RegulationRule] = []
    for rdef in defs:
        row = rule_store.upsert_rule_definition(db, rdef, preserve_active=False)
        saved.append(row)
    db.commit()
    for row in saved:
        db.refresh(row)
    rule_store.invalidate_cache()
    return saved


@router.patch("/{rule_pk}", response_model=RuleOut)
def patch_rule(
    rule_pk: uuid.UUID,
    payload: RulePatch,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> RegulationRule:
    row = db.get(RegulationRule, rule_pk)
    if not row:
        raise HTTPException(status_code=404, detail="Rule not found")

    if payload.yaml_body is not None:
        try:
            defs = parse_rules_yaml(payload.yaml_body)
            if len(defs) != 1:
                raise ValueError("PATCH requires exactly one rule definition")
            updated = rule_store.upsert_rule_definition(db, defs[0], preserve_active=True)
            row = updated
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Invalid rule YAML: {exc}") from exc

    if payload.active is not None:
        row.active = payload.active
    if payload.severity is not None:
        row.severity = payload.severity

    append_audit_log(
        db,
        actor_type="user",
        actor_id=str(current_user.id),
        action="update_rule",
        entity_type="regulation_rule",
        entity_id=row.rule_id,
        payload={"active": row.active, "severity": row.severity, "version": row.version},
    )
    db.commit()
    db.refresh(row)
    rule_store.invalidate_cache()
    return row


@router.post("/upload", response_model=dict, status_code=status.HTTP_201_CREATED)
async def upload_rules_yaml(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> dict:
    if not (file.filename or "").lower().endswith((".yaml", ".yml")):
        raise HTTPException(status_code=400, detail="Only .yaml / .yml files are accepted")
    raw = (await file.read()).decode("utf-8")
    try:
        defs = parse_rules_yaml(raw)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid rule YAML: {exc}") from exc

    for rdef in defs:
        rule_store.upsert_rule_definition(db, rdef, preserve_active=False)
    db.commit()
    rule_store.invalidate_cache()
    return {"upserted": len(defs), "rule_ids": [d.rule_id for d in defs]}
