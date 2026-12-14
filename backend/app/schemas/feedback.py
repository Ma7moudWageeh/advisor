"""AdVisor Backend — Feedback & Residual Schemas.

Encodes the API contract and invariants for POST /api/v1/feedback/log-actuals.
Reference: docs/04_system_architecture_and_specs.md §3.4.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator

from backend.app.schemas.common import MetaResponse, PlatformEnum


class ActualsSourceEnum(str, Enum):
    MANUAL = "manual"
    CSV_IMPORT = "csv_import"
    API_IMPORT = "api_import"


class ActualMetrics(BaseModel):
    """Raw post-publication metrics observed on platform."""

    follower_count_at_publish: int = Field(..., ge=0, description="Follower count when post went live.")
    reach: Optional[int] = Field(None, ge=0, description="Unique account reach.")
    views: Optional[int] = Field(None, ge=0, description="Video views / impressions.")
    likes: int = Field(..., ge=0, description="Total likes.")
    comments: int = Field(..., ge=0, description="Total comments.")
    shares: int = Field(..., ge=0, description="Total shares/sends.")
    saves: Optional[int] = Field(None, ge=0, description="Total saves/bookmarks.")


class FeedbackLogRequest(BaseModel):
    """Input payload for recording observed post performance."""

    strategy_id: str = Field(..., description="Parent strategy UUID.")
    slot_id: str = Field(..., description="Slot ID from schedule.")
    blueprint_id: Optional[str] = Field(None, description="Linked blueprint UUID, if any.")
    platform: PlatformEnum = Field(..., description="Publishing platform.")
    published_at: str = Field(..., description="ISO 8601 publication timestamp.")
    actuals: ActualMetrics = Field(..., description="Observed platform metrics.")
    actuals_source: ActualsSourceEnum = Field(
        default=ActualsSourceEnum.MANUAL,
        description="Provenance origin of the actuals.",
    )
    observed_at: str = Field(..., description="ISO 8601 observation timestamp.")

    @field_validator("published_at", "observed_at")
    @classmethod
    def validate_iso_timestamps(cls, v: str) -> str:
        try:
            datetime.fromisoformat(v.replace("Z", "+00:00"))
            return v
        except Exception:
            raise ValueError(f"Invalid ISO 8601 timestamp: '{v}'.")


class ActualScoresResponse(BaseModel):
    """Target scores recomputed with identical mathematical formulas."""

    S_reach: Optional[float] = Field(None, description="ln(1 + reach / (followers + 1.0))")
    S_save: Optional[float] = Field(None, description="saves / (likes + saves + 10.0)")
    S_loyalty: float = Field(..., description="(3*shares + 2*comments) / (likes + 10.0)")


class PredictedScoresResponse(BaseModel):
    primary_objective: str
    predicted_score_normalized: float


class ResidualsResponse(BaseModel):
    """Prediction error telemetry for continuous residual learning."""

    primary_objective: str
    actual_normalized: float
    predicted_normalized: float
    residual: float = Field(..., description="actual_normalized - predicted_normalized")
    within_p10_p90: bool = Field(..., description="True if actual falls inside [P10, P90] interval.")


class AccountRollupResponse(BaseModel):
    """Historical aggregate error metrics for this account/strategy."""

    n_logged_posts: int
    mean_residual: float
    residual_std: float


class TrainingEligibilityResponse(BaseModel):
    """Gating eligibility for Phase 14 post-MVP residual learning."""

    eligible_for_phase4_residual_learning: bool
    reasons: List[str] = Field(default_factory=list)


class FeedbackLogResponse(BaseModel):
    """Full response envelope for POST /api/v1/feedback/log-actuals."""

    feedback_id: str
    strategy_id: str
    maturity_hours: int
    actual_scores: ActualScoresResponse
    predicted_scores: PredictedScoresResponse
    residuals: ResidualsResponse
    account_rollup: AccountRollupResponse
    training_eligibility: TrainingEligibilityResponse
    meta: MetaResponse
