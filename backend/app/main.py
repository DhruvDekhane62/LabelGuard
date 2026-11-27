import logging
import os
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1 import api_router
from app.api.v1.health import health_check
from app.core.config import get_settings
from app.core.logging import configure_logging, request_id_ctx

settings = get_settings()
configure_logging(settings.LOG_LEVEL)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="LabelGuard API",
    version="0.1.0",
    description=(
        "AI-assisted medical device label compliance platform. "
        "Deterministic rules decide. AI only suggests. Humans approve."
    ),
    docs_url="/docs",
    openapi_url="/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_request_id(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    token = request_id_ctx.set(req_id)
    try:
        response = await call_next(request)
        response.headers["X-Request-ID"] = req_id
        return response
    finally:
        request_id_ctx.reset(token)


@app.get("/health", tags=["health"])
def root_health() -> dict:
    return health_check()


app.include_router(api_router, prefix="/api/v1")

storage_root = os.path.abspath(os.path.join(settings.UPLOAD_DIR, ".."))
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
os.makedirs(settings.GENERATED_DIR, exist_ok=True)
app.mount("/storage", StaticFiles(directory=storage_root), name="storage")

# Optional single-port local serving of the built Vite SPA when running outside Docker
_frontend_dist = Path(__file__).resolve().parents[2].parent / "frontend" / "dist"
if (_frontend_dist / "index.html").is_file():
    _assets_dir = _frontend_dist / "assets"
    if _assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(_assets_dir)), name="frontend-assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        if full_path.startswith(("api/", "storage/", "docs", "redoc", "openapi.json", "health")):
            raise HTTPException(status_code=404, detail="Not found")
        candidate = (_frontend_dist / full_path).resolve()
        if full_path and candidate.is_file() and str(candidate).startswith(str(_frontend_dist.resolve())):
            return FileResponse(str(candidate))
        return FileResponse(str(_frontend_dist / "index.html"))
