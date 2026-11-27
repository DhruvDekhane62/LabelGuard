import os
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.deps import require_any_authenticated, require_reviewer_or_admin
from app.db.session import get_db
from app.models.analysis import DiffResult
from app.models.label import LabelVersion
from app.models.user import User
from app.schemas.analysis import DiffOut, DiffRequest
from app.services.audit.hash_chain import append_audit_log
from app.services.diff.artwork_diff import compute_artwork_diff

router = APIRouter(prefix="/diff")


def _to_storage_url(file_path: str | None) -> str | None:
    if not file_path:
        return None
    settings = get_settings()
    storage_root = os.path.abspath(os.path.join(settings.UPLOAD_DIR, ".."))
    abs_p = os.path.abspath(file_path)
    if abs_p.startswith(storage_root):
        rel = os.path.relpath(abs_p, storage_root).replace("\\", "/")
        return f"/storage/{rel}"
    return f"/storage/generated/{Path(file_path).name}"


@router.get("", response_model=list[DiffOut])
def list_diffs(
    db: Session = Depends(get_db),
    _: User = Depends(require_any_authenticated),
) -> list[DiffOut]:
    rows = db.scalars(select(DiffResult).order_by(DiffResult.created_at.desc()).limit(50)).all()
    return [
        DiffOut(
            id=row.id,
            old_version_id=row.old_version_id,
            new_version_id=row.new_version_id,
            text_changes=row.text_changes,
            barcode_changes=row.barcode_changes,
            layout_changes=row.layout_changes,
            redline_image_path=row.redline_image_path,
            redline_image_url=_to_storage_url(row.redline_image_path),
            ssim_score=row.ssim_score,
            created_at=row.created_at,
        )
        for row in rows
    ]


@router.post("", response_model=DiffOut)
def create_diff(
    payload: DiffRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_reviewer_or_admin),
) -> DiffOut:
    old_lv = db.scalar(
        select(LabelVersion)
        .options(selectinload(LabelVersion.elements))
        .where(LabelVersion.id == payload.old_version_id)
    )
    new_lv = db.scalar(
        select(LabelVersion)
        .options(selectinload(LabelVersion.elements))
        .where(LabelVersion.id == payload.new_version_id)
    )
    if not old_lv or not new_lv:
        raise HTTPException(status_code=404, detail="One or both LabelVersions not found")

    old_els = [
        {"element_type": e.element_type, "field_name": e.field_name, "value": e.value, "bbox": e.bbox}
        for e in old_lv.elements
    ]
    new_els = [
        {"element_type": e.element_type, "field_name": e.field_name, "value": e.value, "bbox": e.bbox}
        for e in new_lv.elements
    ]

    settings = get_settings()
    computed = compute_artwork_diff(
        old_image_path=old_lv.rendered_image_path or old_lv.file_path,
        new_image_path=new_lv.rendered_image_path or new_lv.file_path,
        old_text=old_lv.extracted_text or "",
        new_text=new_lv.extracted_text or "",
        old_fields=old_lv.extracted_fields or {},
        new_fields=new_lv.extracted_fields or {},
        old_elements=old_els,
        new_elements=new_els,
        output_dir=settings.GENERATED_DIR,
    )

    row = DiffResult(
        old_version_id=old_lv.id,
        new_version_id=new_lv.id,
        text_changes=computed.text_changes,
        barcode_changes=computed.barcode_changes,
        layout_changes=computed.layout_changes,
        redline_image_path=computed.redline_image_path,
        ssim_score=computed.ssim_score,
    )
    db.add(row)
    db.flush()
    append_audit_log(
        db,
        actor_type="user",
        actor_id=str(current_user.id),
        action="compute_artwork_diff",
        entity_type="diff_result",
        entity_id=str(row.id),
        payload={
            "old_version_id": str(old_lv.id),
            "new_version_id": str(new_lv.id),
            "ssim_score": computed.ssim_score,
        },
    )
    db.commit()
    db.refresh(row)

    return DiffOut(
        id=row.id,
        old_version_id=row.old_version_id,
        new_version_id=row.new_version_id,
        text_changes=row.text_changes,
        barcode_changes=row.barcode_changes,
        layout_changes=row.layout_changes,
        redline_image_path=row.redline_image_path,
        redline_image_url=_to_storage_url(row.redline_image_path),
        ssim_score=row.ssim_score,
        created_at=row.created_at,
    )


@router.get("/{diff_id}", response_model=DiffOut)
def get_diff(
    diff_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_any_authenticated),
) -> DiffOut:
    row = db.get(DiffResult, diff_id)
    if not row:
        raise HTTPException(status_code=404, detail="DiffResult not found")
    return DiffOut(
        id=row.id,
        old_version_id=row.old_version_id,
        new_version_id=row.new_version_id,
        text_changes=row.text_changes,
        barcode_changes=row.barcode_changes,
        layout_changes=row.layout_changes,
        redline_image_path=row.redline_image_path,
        redline_image_url=_to_storage_url(row.redline_image_path),
        ssim_score=row.ssim_score,
        created_at=row.created_at,
    )
