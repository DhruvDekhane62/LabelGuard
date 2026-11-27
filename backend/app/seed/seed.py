"""Full idempotent database & synthetic label seed entrypoint (`python -m app.seed.seed`)."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models.analysis import DiffResult
from app.models.compliance import AISuggestion, Approval, Finding
from app.models.label import Label, LabelElement, LabelVersion
from app.models.product import Language, Market, Product
from app.models.user import User
from app.seed.label_generator import generate_label_png
from app.seed.seed_base import seed_base
from app.seed.specs import build_synthetic_specs
from app.services.ai_assist.chain import generate_finding_suggestion
from app.services.audit.hash_chain import append_audit_log
from app.services.diff.artwork_diff import compute_artwork_diff
from app.services.rules.runner import validate_label_version

SEED_DIR = Path(__file__).resolve().parent
CSV_PATH = SEED_DIR / "sample_products.csv"
GROUND_TRUTH_PATH = SEED_DIR / "ground_truth.json"


def _parse_bool(val: str | None) -> bool:
    return str(val or "").strip().lower() in {"1", "true", "yes", "y"}


def seed_products_from_csv(db: Session) -> dict[str, Product]:
    product_map: dict[str, Product] = {}
    with CSV_PATH.open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            udi_di = row["udi_di"].strip()
            existing = db.scalar(select(Product).where(Product.udi_di == udi_di))
            master_data = {
                "manufacturer_address": row["manufacturer_address"].strip(),
                "rx_only": _parse_bool(row["rx_only"]),
                "ce_notified_body": row["ce_notified_body"].strip(),
                "authorized_rep": row["authorized_rep"].strip(),
                "sterilization_method": row["sterilization_method"].strip(),
                "symbol_edition": row["symbol_edition"].strip(),
            }
            if existing:
                product_map[udi_di] = existing
                continue
            prod = Product(
                name=row["name"].strip(),
                model_no=row["model_no"].strip(),
                manufacturer=row["manufacturer"].strip(),
                device_class=row["device_class"].strip(),
                udi_di=udi_di,
                gudid_ref=row["gudid_ref"].strip(),
                sterile=_parse_bool(row["sterile"]),
                single_use=_parse_bool(row["single_use"]),
                shelf_life_months=int(row["shelf_life_months"]) if row["shelf_life_months"].strip() else None,
                master_data=master_data,
                is_synthetic=True,
            )
            db.add(prod)
            db.flush()
            product_map[udi_di] = prod
    db.commit()
    return product_map


def run_seed() -> dict[str, int]:
    settings = get_settings()
    with SessionLocal() as db:
        base_summary = seed_base(db)
        product_map = seed_products_from_csv(db)

        existing_versions = db.scalar(select(func.count(LabelVersion.id))) or 0
        if existing_versions > 0 and GROUND_TRUTH_PATH.exists():
            return {**base_summary, "products": len(product_map), "label_versions_created": 0}

        markets = {m.code: m for m in db.scalars(select(Market)).all()}
        languages = {l.code: l for l in db.scalars(select(Language)).all()}
        reviewer = db.scalar(select(User).where(User.email == "reviewer@labelguard.dev"))
        admin = db.scalar(select(User).where(User.email == "admin@labelguard.dev"))

        specs = build_synthetic_specs()
        ground_truth: list[dict] = []
        created_versions: dict[str, LabelVersion] = {}
        label_cache: dict[tuple[str, str, str, str], Label] = {}

        for spec in specs:
            prod = product_map[spec.product_udi]
            mkt = markets[spec.market_code]
            lang = languages[spec.language_code]

            key = (str(prod.id), str(mkt.id), str(lang.id), spec.label_type)
            lbl = label_cache.get(key)
            if not lbl:
                lbl = db.scalar(
                    select(Label).where(
                        Label.product_id == prod.id,
                        Label.market_id == mkt.id,
                        Label.language_id == lang.id,
                        Label.label_type == spec.label_type,
                    )
                )
                if not lbl:
                    lbl = Label(
                        product_id=prod.id,
                        market_id=mkt.id,
                        language_id=lang.id,
                        label_type=spec.label_type,
                    )
                    db.add(lbl)
                    db.flush()
                label_cache[key] = lbl

            img_path, text, fields, el_dicts = generate_label_png(
                spec, product_name=prod.name, output_dir=settings.GENERATED_DIR
            )
            file_bytes = Path(img_path).read_bytes()
            file_hash = hashlib.sha256(file_bytes).hexdigest()

            lv = LabelVersion(
                label_id=lbl.id,
                version_no=spec.version_no,
                file_path=img_path,
                rendered_image_path=img_path,
                file_hash=file_hash,
                extracted_text=text,
                extracted_fields=fields,
                state="Draft",
                created_by=reviewer.id if reviewer else None,
            )
            db.add(lv)
            db.flush()

            for el in el_dicts:
                db.add(
                    LabelElement(
                        label_version_id=lv.id,
                        element_type=el["element_type"],
                        field_name=el.get("field_name"),
                        value=el["value"],
                        bbox=el["bbox"],
                        confidence=el.get("confidence"),
                        source_field_ref=el.get("source_field_ref"),
                    )
                )
            db.commit()

            # Run deterministic rule validation
            findings = validate_label_version(db, lv.id, actor_id=str(reviewer.id) if reviewer else None)

            # Pre-populate AI fallback Suggestions for first few findings
            for f in findings[:2]:
                gen = generate_finding_suggestion(
                    rule_id=f.rule_id,
                    clause=(f.evidence or {}).get("clause", "Regulation"),
                    fix_hint=(f.evidence or {}).get("fix_hint", f.message),
                    evidence=f.evidence or {},
                    element_value="",
                    master_data=dict(prod.master_data or {}),
                    product_attrs={"udi_di": prod.udi_di, "manufacturer": prod.manufacturer, "model_no": prod.model_no},
                )
                db.add(
                    AISuggestion(
                        finding_id=f.id,
                        label_version_id=lv.id,
                        suggestion_type="finding_fix",
                        suggestion_text=gen["suggestion_text"],
                        rationale=gen["rationale"],
                        model=gen["model"],
                        confidence_note=gen["confidence_note"],
                        status="Pending",
                        source=gen["source"],
                    )
                )

            # Transition workflow to spec.target_state with approval trail
            actor = reviewer or admin
            if spec.target_state in {"Review", "Approved", "Released"} and actor:
                db.add(Approval(label_version_id=lv.id, from_state="Draft", to_state="Review", actor_id=actor.id, comment="Submitted for QA review"))
                lv.state = "Review"
            if spec.target_state in {"Approved", "Released"} and actor:
                db.add(Approval(label_version_id=lv.id, from_state="Review", to_state="Approved", actor_id=actor.id, comment="All rules verified passing"))
                lv.state = "Approved"
            if spec.target_state == "Released" and actor:
                db.add(Approval(label_version_id=lv.id, from_state="Approved", to_state="Released", actor_id=actor.id, comment="Released & locked for distribution"))
                lv.state = "Released"
                for f in findings:
                    f.status = "Resolved"

            append_audit_log(
                db,
                actor_type="user",
                actor_id=str(actor.id) if actor else None,
                action="seed_label_version",
                entity_type="label_version",
                entity_id=str(lv.id),
                payload={"slug": spec.slug, "state": lv.state, "findings": len(findings)},
            )
            db.commit()
            created_versions[spec.slug] = lv

            ground_truth.append(
                {
                    "slug": spec.slug,
                    "label_version_id": str(lv.id),
                    "product_udi": spec.product_udi,
                    "market_code": spec.market_code,
                    "language_code": spec.language_code,
                    "defect_summary": spec.defect_summary,
                    "expected_rule_ids": spec.expected_rule_ids,
                }
            )

        # Pre-compute redline DiffResult for v1.0 -> v1.1 pairs so Redline view works immediately
        for old_slug, new_slug in [
            ("staplex_us_en_v1_0", "staplex_us_en_v1_1"),
            ("staplex_eu_de_v1_0", "staplex_eu_de_v1_1"),
            ("orthofix_eu_es_v1_0", "orthofix_eu_es_v1_1"),
        ]:
            v_old = created_versions.get(old_slug)
            v_new = created_versions.get(new_slug)
            if v_old and v_new:
                comp = compute_artwork_diff(
                    old_image_path=v_old.rendered_image_path,
                    new_image_path=v_new.rendered_image_path,
                    old_text=v_old.extracted_text,
                    new_text=v_new.extracted_text,
                    old_fields=v_old.extracted_fields,
                    new_fields=v_new.extracted_fields,
                    old_elements=[],
                    new_elements=[],
                    output_dir=settings.GENERATED_DIR,
                )
                db.add(
                    DiffResult(
                        old_version_id=v_old.id,
                        new_version_id=v_new.id,
                        text_changes=comp.text_changes,
                        barcode_changes=comp.barcode_changes,
                        layout_changes=comp.layout_changes,
                        redline_image_path=comp.redline_image_path,
                        ssim_score=comp.ssim_score,
                    )
                )
        db.commit()

        GROUND_TRUTH_PATH.write_text(json.dumps(ground_truth, indent=2), encoding="utf-8")
        return {
            **base_summary,
            "products": len(product_map),
            "label_versions_created": len(created_versions),
        }


if __name__ == "__main__":
    print("Running full LabelGuard seed...")
    summary = run_seed()
    print("Seed complete:", summary)
