"""AdVisor Backend — Feedback & Residual API Endpoints.

Implements POST /api/v1/feedback/log-actuals and GET /api/v1/feedback/strategy/{id}/residuals.
Reference: docs/04_system_architecture_and_specs.md §3.4.
"""

from typing import Any, Dict, List
import uuid
from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.core.errors import NotFoundError, ValidationError
from backend.app.db.session import get_db
from backend.app.repositories.feedback_repository import FeedbackRepository
from backend.app.schemas.feedback import (
    FeedbackLogRequest,
    FeedbackLogResponse,
)
from backend.app.services.feedback_service import FeedbackService

router = APIRouter(prefix="/feedback", tags=["Feedback & Residuals"])


@router.post(
    "/log-actuals",
    response_model=FeedbackLogResponse,
    status_code=status.HTTP_200_OK,
    summary="Log observed post performance and compute prediction residuals",
)
def log_actuals(
    request: FeedbackLogRequest,
    db: Session = Depends(get_db),
    idempotency_key: str = Header(..., alias="Idempotency-Key", description="Unique client UUID for idempotent retry safety."),
    x_request_id: str = Header(default=None, alias="X-Request-ID"),
) -> FeedbackLogResponse:
    """Computes exact targets, calculates residuals, and persists feedback with idempotency."""
    if not idempotency_key or not idempotency_key.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Header 'Idempotency-Key' is required and must not be empty.",
        )

    req_id = x_request_id or str(uuid.uuid4())
    try:
        response = FeedbackService.log_actuals(
            request=request,
            idempotency_key=idempotency_key.strip(),
            db=db,
            request_id=req_id,
        )
        return response
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except ValidationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Feedback logging failed: {str(exc)}",
        )


@router.get(
    "/strategy/{strategy_id}/residuals",
    summary="Retrieve residual history for a strategy",
)
def get_strategy_residuals(
    strategy_id: str,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Retrieves all logged residuals for a given strategy."""
    residuals = FeedbackRepository.get_residuals_by_strategy_id(db, strategy_id)
    return {
        "strategy_id": strategy_id,
        "n_residuals": len(residuals),
        "residuals": [
            {
                "residual_id": r.residual_id,
                "feedback_id": r.feedback_id,
                "objective": r.objective,
                "actual_normalized": r.actual_normalized,
                "predicted_normalized": r.predicted_normalized,
                "residual": r.residual,
                "within_p10_p90": r.within_p10_p90,
            }
            for r in residuals
        ],
    }
