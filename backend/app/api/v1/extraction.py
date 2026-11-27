import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.deps import require_any_authenticated, require_reviewer_or_admin
from app.db.session import get_db
from app.models.label import LabelVersion
from app.models.user import User
from app.services.extraction.pipeline import (
    get_job_status,
    run_extraction_for_version,
    set_job_status,
)

router = APIRouter()


@router.post("/label-versions/{version_id}/extract", response_model=dict)
def trigger_extraction(
    version_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    sync: bool = Query(False, description="Run synchronously when true"),
    db: Session = Depends(get_db),
    _: User = Depends(require_reviewer_or_admin),
) -> dict:
    lv = db.get(LabelVersion, version_id)
    if not lv:
        raise HTTPException(status_code=404, detail="LabelVersion not found")

    job_id = str(uuid.uuid4())
    set_job_status(
        job_id,
        {
            "job_id": job_id,
            "label_version_id": str(version_id),
            "status": "queued",
        },
    )

    if sync:
        return run_extraction_for_version(version_id, db=db, job_id=job_id)

    background_tasks.add_task(run_extraction_for_version, version_id, None, job_id)
    return {"job_id": job_id, "label_version_id": str(version_id), "status": "queued"}


@router.get("/jobs/{job_id}", response_model=dict)
def get_job(
    job_id: str,
    _: User = Depends(require_any_authenticated),
) -> dict:
    status_obj = get_job_status(job_id)
    if not status_obj:
        raise HTTPException(status_code=404, detail="Job not found")
    return status_obj
