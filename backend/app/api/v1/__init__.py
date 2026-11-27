from fastapi import APIRouter

from app.api.v1.ai import router as ai_router
from app.api.v1.approvals import router as approvals_router
from app.api.v1.audit import router as audit_router
from app.api.v1.auth import router as auth_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.diff import router as diff_router
from app.api.v1.evaluation import router as evaluation_router
from app.api.v1.extraction import router as extraction_router
from app.api.v1.findings import router as findings_router
from app.api.v1.health import router as health_router
from app.api.v1.impact import router as impact_router
from app.api.v1.labels import router as labels_router
from app.api.v1.products import router as products_router
from app.api.v1.reports import router as reports_router
from app.api.v1.rules import router as rules_router

api_router = APIRouter()
api_router.include_router(health_router, tags=["health"])
api_router.include_router(auth_router, tags=["auth"])
api_router.include_router(products_router, tags=["products"])
api_router.include_router(labels_router, tags=["labels"])
api_router.include_router(rules_router, tags=["rules"])
api_router.include_router(extraction_router, tags=["extraction"])
api_router.include_router(findings_router, tags=["findings"])
api_router.include_router(approvals_router, tags=["approvals"])
api_router.include_router(audit_router, tags=["audit"])
api_router.include_router(diff_router, tags=["diff"])
api_router.include_router(impact_router, tags=["impact"])
api_router.include_router(ai_router, tags=["ai"])
api_router.include_router(reports_router, tags=["reports"])
api_router.include_router(dashboard_router, tags=["dashboard"])
api_router.include_router(evaluation_router, tags=["evaluation"])
