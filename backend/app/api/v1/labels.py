import hashlib
import os
import re
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.deps import require_any_authenticated, require_reviewer_or_admin
from app.db.session import get_db
from app.models.label import Label, LabelVersion
from app.models.product import Language, Market, Product
from app.models.user import User
from app.schemas.label import LabelCreate, LabelOut, LabelVersionOut
from app.schemas.product import LanguageOut, MarketOut
from app.services.audit.hash_chain import append_audit_log

router = APIRouter()

ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg"}


def _safe_filename(original: str) -> str:
    base = Path(original or "label.png").name
    stem = re.sub(r"[^A-Za-z0-9._-]", "_", Path(base).stem)[:64] or "label"
    ext = Path(base).suffix.lower()
    return f"{uuid.uuid4().hex}_{stem}{ext}"


@router.get("/markets", response_model=list[MarketOut])
def list_markets(
    db: Session = Depends(get_db),
    _: User = Depends(require_any_authenticated),
) -> list[Market]:
    return list(db.scalars(select(Market).order_by(Market.code)).all())


@router.get("/languages", response_model=list[LanguageOut])
def list_languages(
    db: Session = Depends(get_db),
    _: User = Depends(require_any_authenticated),
) -> list[Language]:
    return list(db.scalars(select(Language).order_by(Language.code)).all())


@router.get("/labels", response_model=list[LabelOut])
def list_labels(
    db: Session = Depends(get_db),
    _: User = Depends(require_any_authenticated),
) -> list[LabelOut]:
    labels = db.scalars(
        select(Label)
        .options(
            selectinload(Label.product),
            selectinload(Label.market),
            selectinload(Label.language),
            selectinload(Label.versions),
        )
        .order_by(Label.created_at.desc())
    ).all()
    out: list[LabelOut] = []
    for lbl in labels:
        out.append(
            LabelOut(
                id=lbl.id,
                product_id=lbl.product_id,
                market_id=lbl.market_id,
                language_id=lbl.language_id,
                label_type=lbl.label_type,
                product_name=lbl.product.name if lbl.product else None,
                market_code=lbl.market.code if lbl.market else None,
                language_code=lbl.language.code if lbl.language else None,
                versions=lbl.versions,
                created_at=lbl.created_at,
            )
        )
    return out


@router.post("/labels", response_model=LabelOut, status_code=status.HTTP_201_CREATED)
def create_label(
    payload: LabelCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_reviewer_or_admin),
) -> LabelOut:
    product = db.get(Product, payload.product_id)
    market = db.get(Market, payload.market_id)
    language = db.get(Language, payload.language_id)
    if not (product and market and language):
        raise HTTPException(status_code=404, detail="Product, market, or language not found")

    label = Label(**payload.model_dump())
    db.add(label)
    db.commit()
    db.refresh(label)
    return LabelOut(
        id=label.id,
        product_id=label.product_id,
        market_id=label.market_id,
        language_id=label.language_id,
        label_type=label.label_type,
        product_name=product.name,
        market_code=market.code,
        language_code=language.code,
        versions=[],
        created_at=label.created_at,
    )


@router.post("/labels/{label_id}/versions", response_model=LabelVersionOut, status_code=status.HTTP_201_CREATED)
async def upload_label_version(
    label_id: uuid.UUID,
    version_no: str = Form("1.0"),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_reviewer_or_admin),
) -> LabelVersion:
    label = db.get(Label, label_id)
    if not label:
        raise HTTPException(status_code=404, detail="Label not found")

    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {sorted(ALLOWED_EXTENSIONS)}",
        )

    settings = get_settings()
    content = await file.read()
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds {settings.MAX_UPLOAD_MB} MB limit",
        )
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    safe_name = _safe_filename(file.filename or "label.png")
    dest_path = os.path.join(settings.UPLOAD_DIR, safe_name)
    with open(dest_path, "wb") as f:
        f.write(content)

    file_hash = hashlib.sha256(content).hexdigest()
    lv = LabelVersion(
        label_id=label.id,
        version_no=version_no.strip() or "1.0",
        file_path=dest_path,
        rendered_image_path=dest_path if ext != ".pdf" else None,
        file_hash=file_hash,
        state="Draft",
        created_by=current_user.id,
    )
    db.add(lv)
    db.flush()
    append_audit_log(
        db,
        actor_type="user",
        actor_id=str(current_user.id),
        action="upload_label_version",
        entity_type="label_version",
        entity_id=str(lv.id),
        payload={"label_id": str(label.id), "version_no": lv.version_no, "file_hash": file_hash},
    )
    db.commit()
    db.refresh(lv)
    return lv


def _storage_url(file_path: str | None) -> str | None:
    if not file_path:
        return None
    settings = get_settings()
    storage_root = os.path.abspath(os.path.join(settings.UPLOAD_DIR, ".."))
    abs_p = os.path.abspath(file_path)
    if abs_p.startswith(storage_root):
        rel = os.path.relpath(abs_p, storage_root).replace("\\", "/")
        return f"/storage/{rel}"
    return None


@router.get("/label-versions/{version_id}", response_model=LabelVersionOut)
def get_label_version(
    version_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_any_authenticated),
) -> LabelVersionOut:
    lv = db.scalar(
        select(LabelVersion)
        .options(selectinload(LabelVersion.elements))
        .where(LabelVersion.id == version_id)
    )
    if not lv:
        raise HTTPException(status_code=404, detail="LabelVersion not found")
    out = LabelVersionOut.model_validate(lv)
    out.image_url = _storage_url(lv.rendered_image_path or lv.file_path)
    return out
