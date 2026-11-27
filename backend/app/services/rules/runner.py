"""Shared helper to validate a LabelVersion against active deterministic rules."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.compliance import Finding, RegulationRule
from app.models.label import Label, LabelElement, LabelVersion
from app.services.audit.hash_chain import append_audit_log
from app.services.rules.rule_store import rule_store
from app.services.rules.validator import EvaluationContext, rule_validator


def validate_label_version(
    db: Session,
    version_id: uuid.UUID,
    actor_id: str | None = None,
    write_audit: bool = True,
) -> list[Finding]:
    lv = db.scalar(
        select(LabelVersion)
        .options(
            selectinload(LabelVersion.label).selectinload(Label.product),
            selectinload(LabelVersion.label).selectinload(Label.market),
            selectinload(LabelVersion.label).selectinload(Label.language),
            selectinload(LabelVersion.elements),
        )
        .where(LabelVersion.id == version_id)
    )
    if not lv:
        raise ValueError("LabelVersion not found")
    if lv.state == "Released":
        raise PermissionError("Released LabelVersion is locked and immutable")

    label = lv.label
    product = label.product
    market = label.market
    language = label.language

    rules = rule_store.get_active_rule_definitions(db)
    if not rules:
        rule_store.sync_directory_to_db(db)
        rules = rule_store.get_active_rule_definitions(db)

    extracted_fields = dict(lv.extracted_fields or {})
    symbols_detected = list(extracted_fields.get("symbols_detected") or [])

    ctx = EvaluationContext(
        extracted_fields=extracted_fields,
        extracted_text=lv.extracted_text or "",
        symbols_detected=symbols_detected,
        master_data=dict(product.master_data or {}),
        product_attrs={
            "udi_di": product.udi_di,
            "manufacturer": product.manufacturer,
            "model_no": product.model_no,
            "device_class": product.device_class,
            "sterile": product.sterile,
            "single_use": product.single_use,
            "shelf_life_months": product.shelf_life_months,
        },
        market_code=market.code,
        required_languages=list(market.required_languages or []),
        label_language_code=language.code,
    )

    results = rule_validator.evaluate(rules, ctx)

    # Map field_name -> element_id for clickable bounding-box linking
    element_by_field: dict[str, uuid.UUID] = {}
    for el in lv.elements:
        if el.field_name and el.field_name not in element_by_field:
            element_by_field[el.field_name] = el.id

    # Replace existing findings on this mutable version deterministically
    db.query(Finding).filter(Finding.label_version_id == lv.id).delete()

    created: list[Finding] = []
    for res in results:
        el_id = element_by_field.get(res.field_name) if res.field_name else None
        finding = Finding(
            label_version_id=lv.id,
            rule_id=res.rule_id,
            severity=res.severity,
            status="Open",
            element_id=el_id,
            message=res.message,
            evidence=res.evidence,
            detected_by="rules_engine",
        )
        db.add(finding)
        created.append(finding)

    db.flush()
    if write_audit:
        append_audit_log(
            db,
            actor_type="system",
            actor_id=actor_id,
            action="validate_label_version",
            entity_type="label_version",
            entity_id=str(lv.id),
            payload={
                "findings_count": len(created),
                "critical_count": sum(1 for f in created if f.severity == "Critical"),
            },
        )
    db.commit()
    for f in created:
        db.refresh(f)
    return created


def enrich_findings(db: Session, findings: list[Finding]) -> list[dict]:
    rule_ids = {f.rule_id for f in findings}
    rules_map: dict[str, RegulationRule] = {}
    if rule_ids:
        rows = db.scalars(select(RegulationRule).where(RegulationRule.rule_id.in_(rule_ids))).all()
        rules_map = {r.rule_id: r for r in rows}

    enriched = []
    for f in findings:
        r = rules_map.get(f.rule_id)
        ev = f.evidence or {}
        enriched.append(
            {
                "id": f.id,
                "label_version_id": f.label_version_id,
                "rule_id": f.rule_id,
                "severity": f.severity,
                "status": f.status,
                "element_id": f.element_id,
                "message": f.message,
                "evidence": ev,
                "detected_by": f.detected_by,
                "created_at": f.created_at,
                "updated_at": f.updated_at,
                "rule_title": r.title if r else ev.get("title") or f.rule_id,
                "regulation": r.regulation if r else ev.get("regulation"),
                "clause": r.clause if r else ev.get("clause"),
                "fix_hint": r.description if r else ev.get("fix_hint"),
            }
        )
    return enriched
