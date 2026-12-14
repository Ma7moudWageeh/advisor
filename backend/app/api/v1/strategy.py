"""AdVisor Backend — Strategy Recommendation API Endpoints.

Implements POST /api/v1/strategy/recommend (deterministic ML output).
Reference: docs/04_system_architecture_and_specs.md §3.1.
"""

from typing import Any, Dict, List
import uuid
from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.repositories.strategy_repository import StrategyRepository
from backend.app.schemas.strategy import (
    StrategyRecommendRequest,
    StrategyRecommendResponse,
)
from backend.app.services.strategy_service import StrategyService

router = APIRouter(prefix="/strategy", tags=["Strategy"])


@router.post(
    "/recommend",
    response_model=StrategyRecommendResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate deterministic social media publishing strategy",
)
def recommend_strategy(
    request: StrategyRecommendRequest,
    db: Session = Depends(get_db),
    x_request_id: str = Header(default=None, alias="X-Request-ID"),
) -> StrategyRecommendResponse:
    """Evaluates 504 candidates via LightGBM, optimizes format split, and persists recommendation."""
    req_id = x_request_id or str(uuid.uuid4())
    try:
        response = StrategyService.recommend(
            request=request,
            db=db,
            request_id=req_id,
        )
        return response
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Strategy inference failed: {str(exc)}",
        )


@router.get(
    "/{strategy_id}",
    summary="Retrieve previously generated strategy",
)
def get_strategy(
    strategy_id: str,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Retrieves strategy record by strategy_id."""
    strategy = StrategyRepository.get_strategy_by_id(db, strategy_id)
    if not strategy:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Strategy '{strategy_id}' not found.",
        )

    payload = strategy.payload
    return {
        "strategy_id": strategy.strategy_id,
        "platform": strategy.platform,
        "business_niche": strategy.business_niche,
        "campaign_goal": strategy.campaign_goal,
        "follower_count_used": strategy.follower_count_used,
        "audience_timezone": strategy.audience_timezone,
        "model_version": strategy.model_version,
        "feature_schema_hash": strategy.feature_schema_hash,
        "created_at": strategy.created_at.isoformat(),
        "format_split": payload.format_split_json if payload else {},
        "feature_family_importance": payload.family_importance_json if payload else {},
        "hook_rules": payload.hook_rules_json if payload else [],
        "data_provenance": payload.provenance_json if payload else {},
    }


@router.get(
    "/{strategy_id}/grid",
    summary="Retrieve full 504 prediction grid for continuous learning",
)
def get_strategy_grid(
    strategy_id: str,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Retrieves full 504 evaluated candidate slots for the given strategy (P6)."""
    strategy = StrategyRepository.get_strategy_by_id(db, strategy_id)
    if not strategy:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Strategy '{strategy_id}' not found.",
        )

    predictions = StrategyRepository.get_predictions_by_strategy_id(db, strategy_id)
    return {
        "strategy_id": strategy_id,
        "total_candidates": len(predictions),
        "candidates": [
            {
                "day_of_week": p.day_of_week,
                "hour_local": p.hour_local,
                "format": p.format,
                "predicted_score": p.predicted_score,
                "score_p10": p.score_p10,
                "score_p90": p.score_p90,
                "confidence_score": p.confidence_score,
                "rank": p.rank,
            }
            for p in predictions
        ],
    }
