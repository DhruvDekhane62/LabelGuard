"""ReportLab PDF generators for findings and compliance summary reports."""

from __future__ import annotations

import io
from datetime import datetime, timezone

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.compliance import Finding
from app.models.label import Label, LabelVersion
from app.services.audit.hash_chain import verify_audit_chain

DISCLAIMER = (
    "Accuracy Disclaimer: Illustrative academic prototype. "
    "Verify all rule clauses against official regulation texts before real-world use."
)


def build_findings_pdf(db: Session) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph("LabelGuard — Compliance Findings Report", styles["Title"]),
        Paragraph(f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}", styles["Normal"]),
        Paragraph(DISCLAIMER, styles["Italic"]),
        Spacer(1, 14),
    ]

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
        .limit(150)
    ).all()

    data = [["Rule ID", "Severity", "Status", "Product / Market", "Message"]]
    for f in rows:
        lv = f.label_version
        lbl = lv.label if lv else None
        prod = lbl.product.name if lbl and lbl.product else "-"
        mkt = lbl.market.code if lbl and lbl.market else "-"
        data.append(
            [
                f.rule_id,
                f.severity,
                f.status,
                f"{prod[:24]} ({mkt})",
                f.message[:95],
            ]
        )

    if len(data) == 1:
        data.append(["-", "-", "-", "-", "No findings recorded."])

    tbl = Table(data, colWidths=[115, 55, 60, 125, 185])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#06222A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#4ADE9A")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    elements.append(tbl)
    doc.build(elements)
    return buf.getvalue()


def build_compliance_summary_pdf(db: Session) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()

    total_versions = db.scalar(select(func.count(LabelVersion.id))) or 0
    open_findings = db.scalar(select(func.count(Finding.id)).where(Finding.status == "Open")) or 0
    critical_findings = (
        db.scalar(select(func.count(Finding.id)).where(Finding.severity == "Critical", Finding.status == "Open")) or 0
    )
    chain = verify_audit_chain(db)

    state_rows = db.execute(
        select(LabelVersion.state, func.count(LabelVersion.id)).group_by(LabelVersion.state)
    ).all()
    sev_rows = db.execute(
        select(Finding.severity, func.count(Finding.id)).group_by(Finding.severity)
    ).all()

    elements = [
        Paragraph("LabelGuard — Executive Compliance Summary", styles["Title"]),
        Paragraph(f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}", styles["Normal"]),
        Paragraph("Core Principle: Deterministic rules decide. AI only suggests. Humans approve.", styles["Normal"]),
        Paragraph(DISCLAIMER, styles["Italic"]),
        Spacer(1, 14),
        Paragraph("Key Metrics", styles["Heading2"]),
    ]

    kpi_table = Table(
        [
            ["Metric", "Value"],
            ["Label Versions Checked", str(total_versions)],
            ["Open Findings", str(open_findings)],
            ["Open Critical Findings", str(critical_findings)],
            ["Audit Hash Chain Integrity", "VERIFIED" if chain["valid"] else f"BROKEN AT SEQ {chain['broken_at_seq']}"],
            ["Total Audit Records", str(chain["total_records"])],
        ],
        colWidths=[240, 260],
    )
    kpi_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0B3540")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#94A3B8")),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
            ]
        )
    )
    elements.extend([kpi_table, Spacer(1, 14), Paragraph("Label Versions by Workflow State", styles["Heading2"])])

    state_data = [["Workflow State", "Count"]] + [[s, str(c)] for s, c in state_rows]
    if len(state_data) == 1:
        state_data.append(["(none)", "0"])
    st_tbl = Table(state_data, colWidths=[240, 260])
    st_tbl.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#94A3B8")), ("FONTSIZE", (0, 0), (-1, -1), 9)]))
    elements.extend([st_tbl, Spacer(1, 14), Paragraph("Findings by Severity", styles["Heading2"])])

    sev_data = [["Severity", "Count"]] + [[s, str(c)] for s, c in sev_rows]
    if len(sev_data) == 1:
        sev_data.append(["(none)", "0"])
    sv_tbl = Table(sev_data, colWidths=[240, 260])
    sv_tbl.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#94A3B8")), ("FONTSIZE", (0, 0), (-1, -1), 9)]))
    elements.append(sv_tbl)

    doc.build(elements)
    return buf.getvalue()
