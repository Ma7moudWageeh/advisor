"""AdVisor Backend — Strategy Service Orchestrator.

Invokes ml_engine deterministic predictor, persists predictions to database,
and formats response conforming strictly to spec §3.1.
Enforces P1 (Code calculates, AI explains) and P6 (Closed-loop persistence).
"""

from datetime import datetime, timezone
from typing import Any, Dict, List
import uuid
import pandas as pd
from sqlalchemy.orm import Session

from backend.app.db.models import Strategy
from backend.app.repositories.strategy_repository import StrategyRepository
from backend.app.schemas.common import MetaResponse
from backend.app.schemas.strategy import (
    DataProvenanceResponse,
    FeatureFamilyImportanceResponse,
    FormatSplitResponse,
    HookRuleItem,
    OptimalWindowItem,
    StrategyRecommendRequest,
    StrategyRecommendResponse,
    StrategyWarningItem,
)
from ml_engine.constants import COLD_START_FOLLOWER_COUNT
from ml_engine.inference.predictor import StrategyPredictor


class StrategyService:
    """Service coordinating deterministic ML predictions with database persistence."""

    @classmethod
    def recommend(
        cls,
        request: StrategyRecommendRequest,
        db: Session,
        request_id: str,
    ) -> StrategyRecommendResponse:
        """Executes 504-candidate evaluation, persists grid, and returns validated response."""
        bundle = StrategyPredictor.get_bundle()

        # Check cold-start follower default
        raw_followers = request.follower_count
        follower_used = COLD_START_FOLLOWER_COUNT if raw_followers is None else raw_followers
        warnings: List[StrategyWarningItem] = []

        if raw_followers is None:
            warnings.append(
                StrategyWarningItem(
                    code="COLD_START_DEFAULT_USED",
                    message="Follower count was not provided; defaulted to 10,000 for cohort calibration.",
                )
            )

        if request.platform.value == "instagram":
            warnings.append(
                StrategyWarningItem(
                    code="CALIBRATED_SAVES_FORMAT_EXTRAPOLATION",
                    message="Instagram saves for Reel/Carousel formats are partly calibrated estimates; treat format comparison as indicative.",
                )
            )

        # Build request dict for predictor
        niche_val = request.business_niche.value
        if niche_val == "retail_ecommerce":
            niche_val = "ecommerce"

        predictor_req: Dict[str, Any] = {
            "platform": request.platform.value,
            "business_niche": niche_val,
            "campaign_goal": request.campaign_goal.value,
            "follower_count": follower_used,
            "audience_timezone": request.audience_timezone,
            "top_k_windows": request.top_k_windows,
            "min_format_share": request.min_format_share,
            "draft_caption": request.draft_caption,
        }

        # Deterministic inference via LightGBM 504-candidate grid
        pred_result = StrategyPredictor.recommend(predictor_req)

        strategy_id = pred_result["strategy_id"]
        scored_grid_df: pd.DataFrame = pred_result["_full_504_grid"]

        # Persist to database (Strategy, 504 Predictions, StrategyPayload)
        strategy_record_dict = {
            "strategy_id": strategy_id,
            "platform": request.platform.value,
            "business_niche": request.business_niche.value,
            "campaign_goal": request.campaign_goal.value,
            "follower_count_used": follower_used,
            "audience_timezone": request.audience_timezone,
            "model_version": bundle.version,
            "feature_schema_hash": bundle.schema_hash,
        }

        payload_dict = {
            "format_split": pred_result["format_split"],
            "feature_family_importance": pred_result["feature_family_importance"],
            "hook_rules": pred_result["hook_rules"],
            "data_provenance": pred_result["data_provenance"],
        }

        StrategyRepository.save_strategy_and_grid(
            db=db,
            strategy_dict=strategy_record_dict,
            scored_grid_df=scored_grid_df,
            payload_dict=payload_dict,
        )

        # Build validated Pydantic response
        model_card = bundle.model_card
        prov_info = model_card.get("data_provenance", {})
        total_rows = (
            prov_info.get("tier_a_observed_count", 0)
            + prov_info.get("tier_b_observed_count", 0)
            + prov_info.get("tier_c_calibrated_count", 0)
        )

        provenance_resp = DataProvenanceResponse(
            training_rows_total=total_rows,
            observed_share=float(pred_result["data_provenance"].get("observed_data_share", 0.0)),
            calibrated_share=float(pred_result["data_provenance"].get("calibrated_data_share", 0.0)),
            tiers_used=["A", "B", "C"],
            saves_source_for_this_request="mixed",
        )

        meta = MetaResponse(
            request_id=request_id,
            model_version=bundle.version,
            feature_schema_hash=bundle.schema_hash,
            generated_at=datetime.now(timezone.utc).isoformat(),
        )

        return StrategyRecommendResponse(
            strategy_id=strategy_id,
            inputs_echo=pred_result["inputs_echo"],
            objective=pred_result["objective"],
            optimal_windows=[OptimalWindowItem(**w) for w in pred_result["optimal_windows"]],
            format_split=FormatSplitResponse(**pred_result["format_split"]),
            feature_family_importance=FeatureFamilyImportanceResponse(**pred_result["feature_family_importance"]),
            hook_rules=[HookRuleItem(**r) for r in pred_result["hook_rules"]],
            data_provenance=provenance_resp,
            warnings=warnings,
            meta=meta,
        )
