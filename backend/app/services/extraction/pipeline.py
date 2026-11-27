"""Background extraction pipeline orchestrating PDF render, OCR, barcode, symbols, and persistence."""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pymupdf

from app.core.config import get_settings
from app.core.redis_client import get_redis
from app.db.session import SessionLocal
from app.models.label import LabelElement, LabelVersion
from app.services.extraction.barcode import decode_barcodes
from app.services.extraction.ocr import extract_structured_fields, run_ocr
from app.services.extraction.symbol_detector import detect_symbols
from app.services.ingestion.pdf_renderer import render_label_to_image

logger = logging.getLogger(__name__)

# In-memory fallback job store if Redis is unreachable in local/unit tests
_LOCAL_JOBS: dict[str, dict[str, Any]] = {}
JOB_TTL_SECONDS = 3600


def set_job_status(job_id: str, payload: dict[str, Any]) -> None:
    _LOCAL_JOBS[job_id] = payload
    try:
        get_redis().setex(f"labelguard:job:{job_id}", JOB_TTL_SECONDS, json.dumps(payload))
    except Exception as exc:
        logger.debug("Redis job status write skipped: %s", exc)


def get_job_status(job_id: str) -> dict[str, Any] | None:
    try:
        raw = get_redis().get(f"labelguard:job:{job_id}")
        if raw:
            return json.loads(raw)
    except Exception as exc:
        logger.debug("Redis job status read skipped: %s", exc)
    return _LOCAL_JOBS.get(job_id)


def _extract_pdf_embedded_text(pdf_path: str) -> str:
    try:
        doc = pymupdf.open(pdf_path)
        try:
            return "\n".join(page.get_text("text") for page in doc).strip()
        finally:
            doc.close()
    except Exception:
        return ""


def run_extraction_for_version(
    version_id: uuid.UUID,
    db=None,
    job_id: str | None = None,
) -> dict[str, Any]:
    """Execute full extraction pipeline on a LabelVersion and persist LabelElements."""
    own_session = db is None
    if own_session:
        db = SessionLocal()

    try:
        if job_id:
            set_job_status(
                job_id,
                {
                    "job_id": job_id,
                    "label_version_id": str(version_id),
                    "status": "running",
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                },
            )

        lv = db.get(LabelVersion, version_id)
        if not lv:
            raise ValueError(f"LabelVersion {version_id} not found")

        settings = get_settings()
        rendered_path = render_label_to_image(lv.file_path, settings.GENERATED_DIR)
        lv.rendered_image_path = rendered_path

        ocr_out = run_ocr(rendered_path)
        full_text = ocr_out.full_text
        if not full_text and Path(lv.file_path).suffix.lower() == ".pdf":
            full_text = _extract_pdf_embedded_text(lv.file_path)

        barcodes = decode_barcodes(rendered_path)
        symbols = detect_symbols(rendered_path, extracted_text=full_text)
        fields, element_dicts = extract_structured_fields(
            text=full_text,
            tokens=ocr_out.tokens,
            barcode_results=barcodes,
            symbol_results=symbols,
        )
        fields["ocr_engine"] = ocr_out.ocr_engine
        fields["barcodes_decoded"] = len(barcodes)
        fields["symbol_detections"] = symbols

        lv.extracted_text = full_text
        lv.extracted_fields = fields

        # Replace previous extracted elements for idempotent re-extraction
        db.query(LabelElement).filter(LabelElement.label_version_id == lv.id).delete()
        for el in element_dicts:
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
        db.refresh(lv)

        result = {
            "job_id": job_id,
            "label_version_id": str(lv.id),
            "status": "completed",
            "elements_count": len(element_dicts),
            "barcodes_count": len(barcodes),
            "symbols_detected": fields.get("symbols_detected", []),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        if job_id:
            set_job_status(job_id, result)
        return result
    except Exception as exc:
        logger.exception("Extraction failed for %s: %s", version_id, exc)
        if job_id:
            set_job_status(
                job_id,
                {
                    "job_id": job_id,
                    "label_version_id": str(version_id),
                    "status": "failed",
                    "error": str(exc),
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                },
            )
        raise
    finally:
        if own_session:
            db.close()
