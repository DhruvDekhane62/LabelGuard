import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.deps import require_any_authenticated, require_reviewer_or_admin
from app.db.session import get_db
from app.models.analysis import DiffResult
from app.models.compliance import AISuggestion, Finding, RegulationRule
from app.models.label import Label, LabelElement, LabelVersion
from app.models.user import User
from app.schemas.ai import (
    AISuggestionOut,
    DiffSummaryRequest,
    SuggestionPatch,
    SuggestRequest,
    TranslationCheckRequest,
)
from app.services.ai_assist.chain import (
    check_ai_rate_limit,
    generate_diff_summary,
    generate_finding_suggestion,
    generate_translation_check,
)
from app.services.ai_assist.similarity import find_similar_past_findings
from app.services.audit.hash_chain import append_audit_log

router = APIRouter(prefix="/ai")


def _to_out(row: AISuggestion, similar: list[dict] | None = None) -> AISuggestionOut:
    display_label = (
        "Suggestion (template, AI unavailable)"
        if row.source == "template_fallback"
        else "Suggestion"
    )
    return AISuggestionOut(
        id=row.id,
        finding_id=row.finding_id,
        label_version_id=row.label_version_id,
        suggestion_type=row.suggestion_type,
        label=display_label,
        suggestion_text=row.suggestion_text,
        rationale=row.rationale,
        model=row.model,
        confidence_note=row.confidence_note,
        status=row.status,
        decided_by=row.decided_by,
        source=row.source,
        similar_findings=similar or [],
        created_at=row.created_at,
    )


@router.post("/suggest", response_model=AISuggestionOut)
def suggest_for_finding(
    payload: SuggestRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_any_authenticated),
) -> AISuggestionOut:
    if not check_ai_rate_limit(str(current_user.id)):
        raise HTTPException(status_code=429, detail="AI rate limit exceeded; retry shortly.")

    finding = db.get(Finding, payload.finding_id)
    if not finding:
        raise HTTPException(status_code=404, detail="Finding not found")

    lv = db.scalar(
        select(LabelVersion)
        .options(selectinload(LabelVersion.label).selectinload(Label.product))
        .where(LabelVersion.id == finding.label_version_id)
    )
    if not lv:
        raise HTTPException(status_code=404, detail="LabelVersion not found")

    rule = db.scalar(select(RegulationRule).where(RegulationRule.rule_id == finding.rule_id))
    el = db.get(LabelElement, finding.element_id) if finding.element_id else None
    product = lv.label.product

    clause = (rule.clause if rule else None) or (finding.evidence or {}).get("clause") or "General medical labeling"
    fix_hint = (rule.description if rule else None) or (finding.evidence or {}).get("fix_hint") or finding.message

    gen = generate_finding_suggestion(
        rule_id=finding.rule_id,
        clause=clause,
        fix_hint=fix_hint,
        evidence=finding.evidence or {},
        element_value=el.value if el else "",
        master_data=dict(product.master_data or {}),
        product_attrs={
            "name": product.name,
            "model_no": product.model_no,
            "manufacturer": product.manufacturer,
            "udi_di": product.udi_di,
            "sterile": product.sterile,
            "single_use": product.single_use,
        },
    )

    suggestion = AISuggestion(
        finding_id=finding.id,
        label_version_id=lv.id,
        suggestion_type="finding_fix",
        suggestion_text=gen["suggestion_text"],
        rationale=gen["rationale"],
        model=gen["model"],
        confidence_note=gen["confidence_note"],
        status="Pending",
        source=gen["source"],
    )
    db.add(suggestion)
    db.flush()
    append_audit_log(
        db,
        actor_type="ai",
        actor_id=gen["model"],
        action="ai_suggest_fix",
        entity_type="ai_suggestion",
        entity_id=str(suggestion.id),
        payload={"finding_id": str(finding.id), "rule_id": finding.rule_id, "source": gen["source"]},
    )
    db.commit()
    db.refresh(suggestion)

    similar = find_similar_past_findings(db, finding)
    return _to_out(suggestion, similar=similar)


@router.post("/translation-check", response_model=AISuggestionOut)
def check_translation(
    payload: TranslationCheckRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_any_authenticated),
) -> AISuggestionOut:
    if not check_ai_rate_limit(str(current_user.id)):
        raise HTTPException(status_code=429, detail="AI rate limit exceeded; retry shortly.")

    gen = generate_translation_check(
        source_text=payload.source_text,
        target_text=payload.target_text,
        source_lang=payload.source_lang,
        target_lang=payload.target_lang,
    )

    lv_id = payload.label_version_id
    if lv_id is None:
        any_lv = db.scalar(select(LabelVersion.id).limit(1))
        if not any_lv:
            raise HTTPException(status_code=400, detail="label_version_id is required when no label versions exist")
        lv_id = any_lv

    suggestion = AISuggestion(
        finding_id=None,
        label_version_id=lv_id,
        suggestion_type="translation_check",
        suggestion_text=gen["suggestion_text"],
        rationale=gen["rationale"],
        model=gen["model"],
        confidence_note=gen["confidence_note"],
        status="Pending",
        source=gen["source"],
    )
    db.add(suggestion)
    db.flush()
    append_audit_log(
        db,
        actor_type="ai",
        actor_id=gen["model"],
        action="ai_translation_check",
        entity_type="ai_suggestion",
        entity_id=str(suggestion.id),
        payload={"source_lang": payload.source_lang, "target_lang": payload.target_lang, "source": gen["source"]},
    )
    db.commit()
    db.refresh(suggestion)
    return _to_out(suggestion)


@router.post("/diff-summary", response_model=AISuggestionOut)
def summarize_diff(
    payload: DiffSummaryRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_any_authenticated),
) -> AISuggestionOut:
    if not check_ai_rate_limit(str(current_user.id)):
        raise HTTPException(status_code=429, detail="AI rate limit exceeded; retry shortly.")

    diff = db.get(DiffResult, payload.diff_id)
    if not diff:
        raise HTTPException(status_code=404, detail="DiffResult not found")

    gen = generate_diff_summary(
        text_changes=diff.text_changes or [],
        barcode_changes=diff.barcode_changes or [],
        layout_changes=diff.layout_changes or [],
        ssim_score=diff.ssim_score,
    )

    suggestion = AISuggestion(
        finding_id=None,
        label_version_id=diff.new_version_id,
        suggestion_type="diff_summary",
        suggestion_text=gen["suggestion_text"],
        rationale=gen["rationale"],
        model=gen["model"],
        confidence_note=gen["confidence_note"],
        status="Pending",
        source=gen["source"],
    )
    db.add(suggestion)
    db.flush()
    append_audit_log(
        db,
        actor_type="ai",
        actor_id=gen["model"],
        action="ai_diff_summary",
        entity_type="ai_suggestion",
        entity_id=str(suggestion.id),
        payload={"diff_id": str(diff.id), "source": gen["source"]},
    )
    db.commit()
    db.refresh(suggestion)
    return _to_out(suggestion)


@router.patch("/suggestions/{suggestion_id}", response_model=AISuggestionOut)
def decide_suggestion(
    suggestion_id: uuid.UUID,
    payload: SuggestionPatch,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_reviewer_or_admin),
) -> AISuggestionOut:
    row = db.get(AISuggestion, suggestion_id)
    if not row:
        raise HTTPException(status_code=404, detail="AISuggestion not found")

    if payload.suggestion_text is not None:
        row.suggestion_text = payload.suggestion_text
    row.status = payload.status
    row.decided_by = current_user.id

    append_audit_log(
        db,
        actor_type="user",
        actor_id=str(current_user.id),
        action=f"ai_suggestion_{payload.status.lower()}",
        entity_type="ai_suggestion",
        entity_id=str(row.id),
        payload={"finding_id": str(row.finding_id) if row.finding_id else None, "status": row.status},
    )
    db.commit()
    db.refresh(row)
    return _to_out(row)


@router.get("/label-versions/{version_id}/suggestions", response_model=list[AISuggestionOut])
def list_version_suggestions(
    version_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_any_authenticated),
) -> list[AISuggestionOut]:
    rows = list(
        db.scalars(
            select(AISuggestion)
            .where(AISuggestion.label_version_id == version_id)
            .order_by(AISuggestion.created_at.desc())
        ).all()
    )
    return [_to_out(r) for r in rows]
