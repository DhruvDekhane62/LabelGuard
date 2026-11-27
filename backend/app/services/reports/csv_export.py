"""CSV export generators for findings and hash-chained audit logs."""

from __future__ import annotations

import csv
import io

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.analysis import AuditLog
from app.models.compliance import Finding
from app.models.label import Label, LabelVersion


def build_findings_csv(db: Session) -> str:
    rows = db.scalars(
        select(Finding)
        .options(
            selectinload(Finding.label_version)
            .selectinload(LabelVersion.label)
            .selectinload(Label.product),
            selectinload(Finding.label_version)
            .selectinload(LabelVersion.label)
            .selectinload(Label.market),
        )
        .order_by(Finding.created_at.desc())
    ).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "finding_id",
            "rule_id",
            "severity",
            "status",
            "detected_by",
            "product",
            "market",
            "version_no",
            "message",
            "created_at",
        ]
    )
    for f in rows:
        lv = f.label_version
        lbl = lv.label if lv else None
        writer.writerow(
            [
                str(f.id),
                f.rule_id,
                f.severity,
                f.status,
                f.detected_by,
                lbl.product.name if lbl and lbl.product else "",
                lbl.market.code if lbl and lbl.market else "",
                lv.version_no if lv else "",
                f.message,
                f.created_at.isoformat(),
            ]
        )
    return buf.getvalue()


def build_audit_csv(db: Session) -> str:
    rows = db.scalars(select(AuditLog).order_by(AuditLog.seq.asc())).all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "seq",
            "created_at",
            "actor_type",
            "actor_id",
            "action",
            "entity_type",
            "entity_id",
            "prev_hash",
            "hash",
        ]
    )
    for r in rows:
        writer.writerow(
            [
                r.seq,
                r.created_at.isoformat(),
                r.actor_type,
                r.actor_id or "",
                r.action,
                r.entity_type,
                r.entity_id or "",
                r.prev_hash,
                r.hash,
            ]
        )
    return buf.getvalue()
