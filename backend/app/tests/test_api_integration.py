import uuid
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.core.deps import get_current_user
from app.main import app


def test_every_api_router_registered_in_openapi():
    paths = set(app.openapi()["paths"].keys())
    expected_routes = [
        "/health",
        "/api/v1/health",
        "/api/v1/auth/login",
        "/api/v1/auth/refresh",
        "/api/v1/auth/me",
        "/api/v1/products",
        "/api/v1/products/import-csv",
        "/api/v1/labels",
        "/api/v1/markets",
        "/api/v1/languages",
        "/api/v1/label-versions/{version_id}/extract",
        "/api/v1/jobs/{job_id}",
        "/api/v1/label-versions/{version_id}/validate",
        "/api/v1/label-versions/{version_id}/findings",
        "/api/v1/findings/{finding_id}",
        "/api/v1/label-versions/{version_id}/transition",
        "/api/v1/label-versions/{version_id}/approvals",
        "/api/v1/diff",
        "/api/v1/impact",
        "/api/v1/ai/suggest",
        "/api/v1/ai/translation-check",
        "/api/v1/ai/diff-summary",
        "/api/v1/ai/suggestions/{suggestion_id}",
        "/api/v1/rules",
        "/api/v1/rules/upload",
        "/api/v1/audit",
        "/api/v1/audit/verify",
        "/api/v1/audit/simulate-tamper",
        "/api/v1/reports/findings.pdf",
        "/api/v1/reports/findings.csv",
        "/api/v1/reports/audit.csv",
        "/api/v1/reports/compliance-summary.pdf",
        "/api/v1/dashboard/summary",
        "/api/v1/evaluation",
    ]
    for route in expected_routes:
        assert route in paths, f"Missing OpenAPI route: {route}"


def test_auth_me_and_evaluation_integration(monkeypatch):
    reviewer = SimpleNamespace(
        id=uuid.uuid4(),
        name="Maya Chen (Reviewer)",
        email="reviewer@labelguard.dev",
        role=SimpleNamespace(name="Reviewer"),
        is_active=True,
    )
    app.dependency_overrides[get_current_user] = lambda: reviewer
    monkeypatch.setattr(
        "app.api.v1.evaluation.evaluate_against_ground_truth",
        lambda db: {
            "total_labels_evaluated": 22,
            "overall": {"tp": 22, "fp": 0, "fn": 0, "precision": 1.0, "recall": 1.0, "f1": 1.0},
            "by_category": [],
            "time_metrics": {"manual_baseline_minutes": 18.0, "automated_minutes": 6.5, "time_saved_pct": 63.9, "assumption": "test"},
            "per_label": [],
        },
    )
    try:
        client = TestClient(app)
        me_resp = client.get("/api/v1/auth/me")
        assert me_resp.status_code == 200
        assert me_resp.json()["role"] == "Reviewer"

        eval_resp = client.get("/api/v1/evaluation")
        assert eval_resp.status_code == 200
        assert eval_resp.json()["overall"]["f1"] == 1.0
    finally:
        app.dependency_overrides.clear()
