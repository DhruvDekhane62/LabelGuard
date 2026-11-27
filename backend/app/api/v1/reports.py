from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.deps import require_any_authenticated
from app.db.session import get_db
from app.models.user import User
from app.services.reports.csv_export import build_audit_csv, build_findings_csv
from app.services.reports.pdf_report import build_compliance_summary_pdf, build_findings_pdf

router = APIRouter(prefix="/reports")


@router.get("/findings.csv")
def download_findings_csv(
    db: Session = Depends(get_db),
    _: User = Depends(require_any_authenticated),
) -> Response:
    csv_text = build_findings_csv(db)
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="labelguard-findings.csv"'},
    )


@router.get("/audit.csv")
def download_audit_csv(
    db: Session = Depends(get_db),
    _: User = Depends(require_any_authenticated),
) -> Response:
    csv_text = build_audit_csv(db)
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="labelguard-audit.csv"'},
    )


@router.get("/findings.pdf")
def download_findings_pdf(
    db: Session = Depends(get_db),
    _: User = Depends(require_any_authenticated),
) -> Response:
    pdf_bytes = build_findings_pdf(db)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="labelguard-findings.pdf"'},
    )


@router.get("/compliance-summary.pdf")
def download_compliance_summary_pdf(
    db: Session = Depends(get_db),
    _: User = Depends(require_any_authenticated),
) -> Response:
    pdf_bytes = build_compliance_summary_pdf(db)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="labelguard-compliance-summary.pdf"'},
    )
