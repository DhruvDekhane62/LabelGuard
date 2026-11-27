import uuid
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.core.deps import get_current_user
from app.main import app


def test_reports_and_dashboard_routes_registered():
    paths = set(app.openapi()["paths"].keys())
    assert "/api/v1/dashboard/summary" in paths
    assert "/api/v1/reports/findings.csv" in paths
    assert "/api/v1/reports/findings.pdf" in paths
    assert "/api/v1/reports/audit.csv" in paths
    assert "/api/v1/reports/compliance-summary.pdf" in paths


def test_reports_require_authentication():
    client = TestClient(app)
    assert client.get("/api/v1/reports/findings.csv").status_code == 401
    assert client.get("/api/v1/dashboard/summary").status_code == 401


def test_reports_accept_authenticated_viewer(monkeypatch):
    viewer = SimpleNamespace(
        id=uuid.uuid4(),
        name="Viewer",
        email="viewer@labelguard.dev",
        role=SimpleNamespace(name="Viewer"),
        is_active=True,
    )
    app.dependency_overrides[get_current_user] = lambda: viewer
    monkeypatch.setattr("app.api.v1.reports.build_findings_csv", lambda db: "finding_id,rule_id\n")
    monkeypatch.setattr("app.api.v1.reports.build_findings_pdf", lambda db: b"%PDF-1.4 mock")
    try:
        client = TestClient(app)
        r_csv = client.get("/api/v1/reports/findings.csv")
        assert r_csv.status_code == 200
        assert "text/csv" in r_csv.headers["content-type"]

        r_pdf = client.get("/api/v1/reports/findings.pdf")
        assert r_pdf.status_code == 200
        assert "application/pdf" in r_pdf.headers["content-type"]
    finally:
        app.dependency_overrides.clear()
