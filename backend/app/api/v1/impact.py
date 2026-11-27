import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.deps import require_any_authenticated, require_reviewer_or_admin
from app.db.session import get_db
from app.models.analysis import ImpactAnalysis
from app.models.label import Label, LabelVersion
from app.models.product import Product
from app.models.user import User
from app.schemas.analysis import ImpactOut, ImpactRequest
from app.services.audit.hash_chain import append_audit_log
from app.services.impact.impact_graph import build_impact_graph_and_affected

router = APIRouter(prefix="/impact")


def _load_product_and_labels(db: Session, product_id: uuid.UUID):
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    labels = db.scalars(
        select(Label)
        .options(
            selectinload(Label.market),
            selectinload(Label.language),
            selectinload(Label.versions).selectinload(LabelVersion.elements),
        )
        .where(Label.product_id == product_id)
    ).all()

    product_dict = {
        "id": str(product.id),
        "name": product.name,
        "model_no": product.model_no,
        "udi_di": product.udi_di,
    }
    label_dicts = []
    for lbl in labels:
        label_dicts.append(
            {
                "id": str(lbl.id),
                "label_type": lbl.label_type,
                "market_code": lbl.market.code if lbl.market else "",
                "market_name": lbl.market.name if lbl.market else "",
                "language_code": lbl.language.code if lbl.language else "",
                "language_name": lbl.language.name if lbl.language else "",
                "versions": [
                    {
                        "id": str(ver.id),
                        "version_no": ver.version_no,
                        "state": ver.state,
                        "elements": [
                            {
                                "field_name": el.field_name,
                                "source_field_ref": el.source_field_ref,
                            }
                            for el in ver.elements
                        ],
                    }
                    for ver in lbl.versions
                ],
            }
        )
    return product, product_dict, label_dicts


@router.post("", response_model=ImpactOut)
def analyze_impact(
    payload: ImpactRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_reviewer_or_admin),
) -> ImpactOut:
    product, product_dict, label_dicts = _load_product_and_labels(db, payload.product_id)
    result = build_impact_graph_and_affected(product_dict, label_dicts, payload.changed_field)
    trigger = {
        "changed_field": payload.changed_field,
        "old_value": getattr(product, payload.changed_field, (product.master_data or {}).get(payload.changed_field)),
        "new_value": payload.new_value,
    }

    row = ImpactAnalysis(
        product_id=product.id,
        trigger_change=trigger,
        affected=result["affected"],
    )
    db.add(row)
    db.flush()
    append_audit_log(
        db,
        actor_type="user",
        actor_id=str(current_user.id),
        action="analyze_impact",
        entity_type="impact_analysis",
        entity_id=str(row.id),
        payload={"product_id": str(product.id), "changed_field": payload.changed_field, "affected_count": len(result["affected"])},
    )
    db.commit()
    db.refresh(row)

    return ImpactOut(
        id=row.id,
        product_id=row.product_id,
        trigger_change=row.trigger_change,
        affected=row.affected,
        graph=result["graph"],
        created_at=row.created_at,
    )


@router.get("/{impact_id}", response_model=ImpactOut)
def get_impact(
    impact_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_any_authenticated),
) -> ImpactOut:
    row = db.get(ImpactAnalysis, impact_id)
    if not row:
        raise HTTPException(status_code=404, detail="ImpactAnalysis not found")

    _, product_dict, label_dicts = _load_product_and_labels(db, row.product_id)
    changed_field = (row.trigger_change or {}).get("changed_field", "manufacturer_address")
    rebuilt = build_impact_graph_and_affected(product_dict, label_dicts, changed_field)

    return ImpactOut(
        id=row.id,
        product_id=row.product_id,
        trigger_change=row.trigger_change,
        affected=row.affected,
        graph=rebuilt["graph"],
        created_at=row.created_at,
    )
