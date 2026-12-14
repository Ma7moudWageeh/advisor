"""AdVisor Backend — Feedback Logging & Residual Evaluation Service.

Implements:
1. Idempotent logging via unique Idempotency-Key.
2. Target consistency: calculates exact targets via ml_engine TargetBuilder.
3. Group z-score standardization using bundle GroupNormalizer statistics.
4. Deterministic residual computation: residual = actual_normalized - predicted_normalized.
5. Quantile interval check: within_p10_p90.
6. Maturity gating (maturity_hours >= 24h).
7. Account error rollup tracking.
8. Persistence to actuals and residuals tables (P6).

Reference: docs/04_system_architecture_and_specs.md §3.4.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import uuid
import numpy as np
from sqlalchemy.orm import Session

from backend.app.core.errors import NotFoundError, ValidationError
from backend.app.core.logging import logger
from backend.app.db.models import Prediction, ScheduleSlot
from backend.app.repositories.feedback_repository import FeedbackRepository
from backend.app.repositories.strategy_repository import StrategyRepository
from backend.app.schemas.common import MetaResponse
from backend.app.schemas.feedback import (
    AccountRollupResponse,
    ActualScoresResponse,
    FeedbackLogRequest,
    FeedbackLogResponse,
    PredictedScoresResponse,
    ResidualsResponse,
    TrainingEligibilityResponse,
)
from ml_engine.constants import CampaignGoal, TargetMetric
from ml_engine.inference.predictor import StrategyPredictor
from ml_engine.preprocessing.group_normalizer import GroupNormalizer, assign_follower_bucket
from ml_engine.preprocessing.target_builder import TargetBuilder


class FeedbackService:
    """Service handling post-publication actuals logging and residual tracking."""

    @classmethod
    def log_actuals(
        cls,
        request: FeedbackLogRequest,
        idempotency_key: str,
        db: Session,
        request_id: str,
    ) -> FeedbackLogResponse:
        """Processes actuals, computes residuals, and persists feedback idempotently."""
        # 1. Idempotency Check
        existing_actual = FeedbackRepository.get_actual_by_idempotency_key(db, idempotency_key)
        if existing_actual and existing_actual.response_json:
            logger.info(f"Returning cached feedback response for idempotency key '{idempotency_key}'.")
            return FeedbackLogResponse(**existing_actual.response_json)

        # 2. Fetch Parent Strategy
        strategy = StrategyRepository.get_strategy_by_id(db, request.strategy_id)
        if not strategy:
            raise NotFoundError(f"Strategy '{request.strategy_id}' not found.")

        platform = strategy.platform
        niche = strategy.business_niche
        goal = strategy.campaign_goal
        bundle = StrategyPredictor.get_bundle()

        # Goal to primary target metric mapping
        goal_to_target = {
            CampaignGoal.REACH_DISCOVERY.value: TargetMetric.S_REACH.value,
            CampaignGoal.ENGAGEMENT_SAVES.value: TargetMetric.S_SAVE.value,
            CampaignGoal.AUDIENCE_LOYALTY.value: TargetMetric.S_LOYALTY.value,
        }
        primary_target = goal_to_target.get(goal, TargetMetric.S_REACH.value)

        # 3. Validate Goal Metric Requirements
        act = request.actuals
        if goal == CampaignGoal.REACH_DISCOVERY.value:
            if act.reach is None and act.views is None:
                raise ValidationError("Campaign goal 'reach_discovery' requires 'reach' or 'views' metric.")
        elif goal == CampaignGoal.ENGAGEMENT_SAVES.value:
            if act.saves is None:
                raise ValidationError("Campaign goal 'engagement_saves' requires 'saves' metric.")
        elif goal == CampaignGoal.AUDIENCE_LOYALTY.value:
            if act.shares is None or act.comments is None:
                raise ValidationError("Campaign goal 'audience_loyalty' requires 'shares' and 'comments' metrics.")

        # 4. Maturity Hours Calculation
        dt_pub = datetime.fromisoformat(request.published_at.replace("Z", "+00:00"))
        dt_obs = datetime.fromisoformat(request.observed_at.replace("Z", "+00:00"))

        if dt_obs < dt_pub:
            raise ValidationError("observed_at timestamp cannot be prior to published_at.")

        maturity_hours = int((dt_obs - dt_pub).total_seconds() / 3600.0)
        is_eligible = maturity_hours >= 24
        reasons = [] if is_eligible else [f"Maturity hours ({maturity_hours}h) < 24h threshold: post is still maturing."]

        # 5. Fetch Slot Prediction & Interval Heads
        slot_record = db.query(ScheduleSlot).filter(ScheduleSlot.slot_id == request.slot_id).first()
        predicted_score = 0.50
        score_p10 = 0.20
        score_p90 = 0.80

        if slot_record:
            predicted_score = float(slot_record.predicted_score)
            # Find matching prediction in grid for interval bounds
            pred_match = (
                db.query(Prediction)
                .filter(
                    Prediction.strategy_id == strategy.strategy_id,
                    Prediction.format == slot_record.format,
                    Prediction.day_of_week == slot_record.day_of_week,
                )
                .first()
            )
            if pred_match:
                score_p10 = float(pred_match.score_p10)
                score_p90 = float(pred_match.score_p90)
            else:
                score_p10 = predicted_score - 0.35
                score_p90 = predicted_score + 0.35
        else:
            # Fallback to strategy grid top prediction
            top_pred = (
                db.query(Prediction)
                .filter(Prediction.strategy_id == strategy.strategy_id)
                .first()
            )
            if top_pred:
                predicted_score = float(top_pred.predicted_score)
                score_p10 = float(top_pred.score_p10)
                score_p90 = float(top_pred.score_p90)

        # 6. Recompute Raw Targets Using Verbatim Formulas
        s_reach = TargetBuilder.compute_s_reach(
            reach=float(act.reach) if act.reach is not None else None,
            follower_count=float(act.follower_count_at_publish),
            views=float(act.views) if act.views is not None else None,
        )
        s_save = TargetBuilder.compute_s_save(
            saves=float(act.saves) if act.saves is not None else None,
            likes=float(act.likes),
        )
        s_loyalty = TargetBuilder.compute_s_loyalty(
            shares=float(act.shares),
            comments=float(act.comments),
            likes=float(act.likes),
        )

        raw_targets = {
            TargetMetric.S_REACH.value: s_reach,
            TargetMetric.S_SAVE.value: s_save,
            TargetMetric.S_LOYALTY.value: s_loyalty,
        }

        # 7. Standardize Actual Score via Cohort GroupNormalizer Stats
        follower_bucket = assign_follower_bucket(act.follower_count_at_publish)
        target_raw_val = raw_targets[primary_target]

        key = GroupNormalizer.make_cohort_key(platform, niche, follower_bucket, primary_target)
        normalizer = bundle.normalizer
        cohort_stat = normalizer.stats.get(key)
        if cohort_stat is None:
            cohort_stat = normalizer.stats.get("_global", {}).get(primary_target, {"mean": 0.0, "std": 1.0})

        mean_val = float(cohort_stat.get("mean", 0.0))
        std_val = float(cohort_stat.get("std", 1.0))
        std_val = std_val if std_val > 1e-6 else 1.0

        actual_normalized = round((target_raw_val - mean_val) / std_val, 2)
        predicted_normalized = round(predicted_score, 2)

        # 8. Compute Residual & Interval Membership
        residual = round(actual_normalized - predicted_normalized, 2)
        within_p10_p90 = bool((score_p10 - 0.01) <= actual_normalized <= (score_p90 + 0.01))

        # 9. Account Rollup History
        existing_residuals = FeedbackRepository.get_residuals_by_strategy_id(db, strategy.strategy_id)
        all_res_vals = [float(r.residual) for r in existing_residuals] + [residual]
        n_logged = len(all_res_vals)
        mean_res = round(float(np.mean(all_res_vals)), 2)
        std_res = round(float(np.std(all_res_vals)), 2) if n_logged >= 2 else 0.0

        # 10. Prepare Response Envelope
        feedback_id = str(uuid.uuid4())

        actual_scores_resp = ActualScoresResponse(
            S_reach=round(s_reach, 4) if not np.isnan(s_reach) else None,
            S_save=round(s_save, 4) if not np.isnan(s_save) else None,
            S_loyalty=round(s_loyalty, 4),
        )

        pred_resp = PredictedScoresResponse(
            primary_objective=primary_target,
            predicted_score_normalized=predicted_normalized,
        )

        residuals_resp = ResidualsResponse(
            primary_objective=primary_target,
            actual_normalized=actual_normalized,
            predicted_normalized=predicted_normalized,
            residual=residual,
            within_p10_p90=within_p10_p90,
        )

        rollup_resp = AccountRollupResponse(
            n_logged_posts=n_logged,
            mean_residual=mean_res,
            residual_std=std_res,
        )

        eligibility_resp = TrainingEligibilityResponse(
            eligible_for_phase4_residual_learning=is_eligible,
            reasons=reasons,
        )

        meta = MetaResponse(
            request_id=request_id,
            model_version=bundle.version,
            feature_schema_hash=bundle.schema_hash,
            generated_at=datetime.now(timezone.utc).isoformat(),
        )

        response_payload = FeedbackLogResponse(
            feedback_id=feedback_id,
            strategy_id=strategy.strategy_id,
            maturity_hours=maturity_hours,
            actual_scores=actual_scores_resp,
            predicted_scores=pred_resp,
            residuals=residuals_resp,
            account_rollup=rollup_resp,
            training_eligibility=eligibility_resp,
            meta=meta,
        )

        # 11. Atomic Database Persistence
        obs_dt_utc = dt_obs.astimezone(timezone.utc)
        residual_persist_data = {
            "objective": primary_target,
            "actual_normalized": actual_normalized,
            "predicted_normalized": predicted_normalized,
            "residual": residual,
            "within_p10_p90": within_p10_p90,
        }

        FeedbackRepository.save_actual_and_residuals(
            db=db,
            feedback_id=feedback_id,
            strategy_id=strategy.strategy_id,
            slot_id=request.slot_id,
            observed_at=obs_dt_utc,
            maturity_hours=maturity_hours,
            actuals_dict=request.actuals.model_dump(),
            actuals_source=request.actuals_source.value,
            idempotency_key=idempotency_key,
            residual_dict=residual_persist_data,
            response_cache=response_payload.model_dump(),
        )

        return response_payload
