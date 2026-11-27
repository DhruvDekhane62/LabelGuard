import csv
import io
import uuid
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import require_any_authenticated, require_reviewer_or_admin
from app.db.session import get_db
from app.models.product import Product
from app.models.user import User
from app.schemas.product import ProductCreate, ProductOut
from app.services.audit.hash_chain import append_audit_log

router = APIRouter(prefix="/products")


def _parse_bool(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    return str(val or "").strip().lower() in {"1", "true", "yes", "y"}


@router.get("", response_model=list[ProductOut])
def list_products(
    db: Session = Depends(get_db),
    _: User = Depends(require_any_authenticated),
) -> list[Product]:
    return list(db.scalars(select(Product).order_by(Product.created_at.desc())).all())


@router.post("", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
def create_product(
    payload: ProductCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_reviewer_or_admin),
) -> Product:
    product = Product(**payload.model_dump())
    db.add(product)
    db.flush()
    append_audit_log(
        db,
        actor_type="user",
        actor_id=str(current_user.id),
        action="create_product",
        entity_type="product",
        entity_id=str(product.id),
        payload={"name": product.name, "udi_di": product.udi_di},
    )
    db.commit()
    db.refresh(product)
    return product


@router.get("/{product_id}", response_model=ProductOut)
def get_product(
    product_id: uuid.UUID,
    db: Session = Depends(get_db),
    _: User = Depends(require_any_authenticated),
) -> Product:
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return product


@router.post("/import-csv", response_model=dict)
async def import_products_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _: User = Depends(require_reviewer_or_admin),
) -> dict:
    if not (file.filename or "").lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV files are accepted")

    raw = await file.read()
    text_stream = io.StringIO(raw.decode("utf-8-sig"))
    reader = csv.DictReader(text_stream)

    created = 0
    updated = 0
    for row in reader:
        udi_di = (row.get("udi_di") or row.get("primary_di") or "").strip()
        model_no = (row.get("model_no") or row.get("version_or_model_number") or "").strip()
        name = (row.get("name") or row.get("brand_name") or "").strip()
        if not (udi_di and model_no and name):
            continue

        master_data = {
            "manufacturer_address": (row.get("manufacturer_address") or "").strip(),
            "rx_only": _parse_bool(row.get("rx_only")),
            "ce_notified_body": (row.get("ce_notified_body") or "").strip(),
            "authorized_rep": (row.get("authorized_rep") or "").strip(),
            "sterilization_method": (row.get("sterilization_method") or "").strip(),
            "symbol_edition": (row.get("symbol_edition") or "ISO 15223-1:2021").strip(),
        }
        shelf_life_raw = (row.get("shelf_life_months") or "").strip()
        shelf_life = int(shelf_life_raw) if shelf_life_raw.isdigit() else None

        existing = db.scalar(select(Product).where(Product.udi_di == udi_di))
        if existing:
            existing.name = name
            existing.model_no = model_no
            existing.manufacturer = (row.get("manufacturer") or row.get("company_name") or existing.manufacturer).strip()
            existing.device_class = (row.get("device_class") or existing.device_class).strip()
            existing.gudid_ref = (row.get("gudid_ref") or existing.gudid_ref)
            existing.sterile = _parse_bool(row.get("sterile"))
            existing.single_use = _parse_bool(row.get("single_use"))
            existing.shelf_life_months = shelf_life
            existing.master_data = {**existing.master_data, **{k: v for k, v in master_data.items() if v != ""}}
            updated += 1
        else:
            product = Product(
                name=name,
                model_no=model_no,
                manufacturer=(row.get("manufacturer") or row.get("company_name") or "Unknown").strip(),
                device_class=(row.get("device_class") or "Class IIa").strip(),
                udi_di=udi_di,
                gudid_ref=(row.get("gudid_ref") or "").strip() or None,
                sterile=_parse_bool(row.get("sterile")),
                single_use=_parse_bool(row.get("single_use")),
                shelf_life_months=shelf_life,
                master_data=master_data,
                is_synthetic=True,
            )
            db.add(product)
            created += 1

    db.commit()
    return {"created": created, "updated": updated}
