from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import require_any_authenticated
from app.db.session import get_db
from app.models.user import User
from app.services.evaluation.evaluator import evaluate_against_ground_truth

router = APIRouter(prefix="/evaluation")


@router.get("", response_model=dict)
def get_evaluation_metrics(
    db: Session = Depends(get_db),
    _: User = Depends(require_any_authenticated),
) -> dict:
    return evaluate_against_ground_truth(db)
