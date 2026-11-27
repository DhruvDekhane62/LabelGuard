"""Evaluation suite computing Precision, Recall, F1 per rule category against ground truth."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.compliance import RegulationRule
from app.models.label import Label, LabelVersion
from app.seed.specs import build_synthetic_specs
from app.services.rules.rule_store import load_yaml_rules_from_dir
from app.services.rules.validator import EvaluationContext, rule_validator

GROUND_TRUTH_PATH = Path(__file__).resolve().parents[2] / "seed" / "ground_truth.json"

MANUAL_BASELINE_MINUTES_PER_LABEL = 18.0
AUTOMATED_MINUTES_PER_LABEL = 6.5
BASELINE_ASSUMPTION = (
    "Documented academic baseline assumes 18.0 min manual line-by-line QA review per multi-region label "
    "(master data lookup, GS1 check digit, symbol audit, date/language check) vs 6.5 min with LabelGuard "
    "automated extraction + deterministic rule pre-screening + human sign-off (~64% time saved)."
)


def _prf(tp: int, fp: int, fn: int) -> dict[str, Any]:
    prec = tp / (tp + fp) if (tp + fp) else 1.0
    rec = tp / (tp + fn) if (tp + fn) else 1.0
    f1 = (2 * prec * rec) / (prec + rec) if (prec + rec) else 0.0
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1": round(f1, 4),
    }


def evaluate_against_ground_truth(db: Session | None = None) -> dict[str, Any]:
    """Evaluate deterministic rules engine precision/recall/F1 across all 22 synthetic fixtures."""
    rules = load_yaml_rules_from_dir()
    rule_category = {r.rule_id: r.regulation for r in rules}
    categories = sorted(set(rule_category.values()))

    cat_counts = {c: {"tp": 0, "fp": 0, "fn": 0} for c in categories}
    total_tp = total_fp = total_fn = 0
    per_label: list[dict[str, Any]] = []

    if db is not None and GROUND_TRUTH_PATH.exists():
        gt_items = json.loads(GROUND_TRUTH_PATH.read_text(encoding="utf-8"))
        for item in gt_items:
            lv = db.scalar(
                select(LabelVersion)
                .options(
                    selectinload(LabelVersion.label).selectinload(Label.product),
                    selectinload(LabelVersion.label).selectinload(Label.market),
                    selectinload(LabelVersion.label).selectinload(Label.language),
                    selectinload(LabelVersion.findings),
                )
                .where(LabelVersion.id == item["label_version_id"])
            )
            if not lv:
                continue
            expected = set(item["expected_rule_ids"])
            predicted = {f.rule_id for f in lv.findings}
            tp_set = expected & predicted
            fp_set = predicted - expected
            fn_set = expected - predicted

            total_tp += len(tp_set)
            total_fp += len(fp_set)
            total_fn += len(fn_set)

            for rid in tp_set:
                c = rule_category.get(rid, "Other")
                cat_counts.setdefault(c, {"tp": 0, "fp": 0, "fn": 0})["tp"] += 1
            for rid in fp_set:
                c = rule_category.get(rid, "Other")
                cat_counts.setdefault(c, {"tp": 0, "fp": 0, "fn": 0})["fp"] += 1
            for rid in fn_set:
                c = rule_category.get(rid, "Other")
                cat_counts.setdefault(c, {"tp": 0, "fp": 0, "fn": 0})["fn"] += 1

            per_label.append(
                {
                    "slug": item["slug"],
                    "market_code": item["market_code"],
                    "defect_summary": item["defect_summary"],
                    "expected_rule_ids": sorted(expected),
                    "predicted_rule_ids": sorted(predicted),
                    "tp": len(tp_set),
                    "fp": len(fp_set),
                    "fn": len(fn_set),
                }
            )
    else:
        # Pure in-memory evaluation directly against specs (for unit tests without DB)
        specs = build_synthetic_specs()
        markets_lang = {"US": ["en"], "EU": ["en", "de", "fr", "es"], "IN": ["en", "hi"], "UK": ["en"]}
        from app.seed.seed import CSV_PATH
        import csv

        prod_by_udi = {}
        with CSV_PATH.open("r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                prod_by_udi[row["udi_di"].strip()] = row

        for spec in specs:
            prow = prod_by_udi[spec.product_udi]
            text = "\n".join(
                [
                    prow["name"],
                    f"Manufacturer: {spec.manufacturer}",
                    spec.manufacturer_address or "",
                    f"EC REP: {spec.authorized_rep}" if spec.authorized_rep else "",
                    f"REF: {spec.model_no}",
                    f"LOT: {spec.lot_number}" if spec.lot_number else "",
                    spec.ce_mark or "",
                    "UKCA" if spec.ukca_text else "",
                    "Rx only" if spec.rx_only_text else "",
                    "Single use. Do not reuse." if spec.single_use_text else "",
                    "Do not use if package is damaged." if spec.package_damaged_text else "",
                ]
            )
            ctx = EvaluationContext(
                extracted_fields={
                    "udi_di": spec.printed_udi,
                    "barcode_udi": spec.barcode_udi,
                    "manufacturer": spec.manufacturer,
                    "manufacturer_address": spec.manufacturer_address or "",
                    "model_no": spec.model_no,
                    "lot_number": spec.lot_number or "",
                    "manufacture_date": spec.manufacture_date,
                    "expiry_date": spec.expiry_date,
                    "ce_mark": spec.ce_mark or "",
                    "authorized_rep": spec.authorized_rep or "",
                    "sterilization_method": spec.sterilization_method or "",
                    "symbol_edition": spec.symbol_edition,
                    "detected_language": spec.language_code,
                },
                extracted_text=text,
                symbols_detected=spec.symbols,
                master_data={
                    "manufacturer_address": prow["manufacturer_address"].strip(),
                    "rx_only": prow["rx_only"].strip().lower() == "true",
                    "ce_notified_body": prow["ce_notified_body"].strip(),
                    "authorized_rep": prow["authorized_rep"].strip(),
                    "sterilization_method": prow["sterilization_method"].strip(),
                    "symbol_edition": prow["symbol_edition"].strip(),
                },
                product_attrs={
                    "udi_di": prow["udi_di"].strip(),
                    "manufacturer": prow["manufacturer"].strip(),
                    "model_no": prow["model_no"].strip(),
                    "device_class": prow["device_class"].strip(),
                    "sterile": prow["sterile"].strip().lower() == "true",
                    "single_use": prow["single_use"].strip().lower() == "true",
                    "shelf_life_months": int(prow["shelf_life_months"]) if prow["shelf_life_months"].strip() else None,
                },
                market_code=spec.market_code,
                required_languages=markets_lang[spec.market_code],
                label_language_code=spec.language_code,
            )
            predicted = {r.rule_id for r in rule_validator.evaluate(rules, ctx)}
            expected = set(spec.expected_rule_ids)
            tp_set = expected & predicted
            fp_set = predicted - expected
            fn_set = expected - predicted

            total_tp += len(tp_set)
            total_fp += len(fp_set)
            total_fn += len(fn_set)

            for rid in tp_set:
                cat_counts[rule_category.get(rid, "Other")]["tp"] += 1
            for rid in fp_set:
                cat_counts[rule_category.get(rid, "Other")]["fp"] += 1
            for rid in fn_set:
                cat_counts[rule_category.get(rid, "Other")]["fn"] += 1

            per_label.append(
                {
                    "slug": spec.slug,
                    "market_code": spec.market_code,
                    "defect_summary": spec.defect_summary,
                    "expected_rule_ids": sorted(expected),
                    "predicted_rule_ids": sorted(predicted),
                    "tp": len(tp_set),
                    "fp": len(fp_set),
                    "fn": len(fn_set),
                }
            )

    time_saved_pct = round(
        ((MANUAL_BASELINE_MINUTES_PER_LABEL - AUTOMATED_MINUTES_PER_LABEL) / MANUAL_BASELINE_MINUTES_PER_LABEL) * 100,
        1,
    )
    by_category = [
        {"category": cat, **_prf(cnt["tp"], cnt["fp"], cnt["fn"])}
        for cat, cnt in sorted(cat_counts.items())
    ]

    return {
        "total_labels_evaluated": len(per_label),
        "overall": _prf(total_tp, total_fp, total_fn),
        "by_category": by_category,
        "time_metrics": {
            "manual_baseline_minutes": MANUAL_BASELINE_MINUTES_PER_LABEL,
            "automated_minutes": AUTOMATED_MINUTES_PER_LABEL,
            "time_saved_pct": time_saved_pct,
            "assumption": BASELINE_ASSUMPTION,
        },
        "per_label": per_label,
    }
