from fastapi import APIRouter

from app.core.config import get_settings
from app.core.redis_client import check_redis_health
from app.db.session import check_db_health

router = APIRouter()


@router.get("/health")
def health_check() -> dict:
    """Return service, Postgres, and Redis health statuses."""
    settings = get_settings()
    db_ok = check_db_health()
    redis_ok = check_redis_health()
    status = "ok" if (db_ok and redis_ok) else "degraded"
    return {
        "status": status,
        "service": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "checks": {
            "postgres": "ok" if db_ok else "unreachable",
            "redis": "ok" if redis_ok else "unreachable",
        },
    }
