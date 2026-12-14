"""AdVisor Backend — Strategy Request & Response Schemas.

Strictly encodes OpenAPI contract and invariants defined in:
docs/04_system_architecture_and_specs.md §3.1.
"""

from typing import Any, Dict, List, Optional
import zoneinfo
from pydantic import BaseModel, Field, field_validator, model_validator

from backend.app.schemas.common import (
    BusinessNicheEnum,
    CampaignGoalEnum,
    MetaResponse,
    PlatformEnum,
)
from ml_engine.constants import (
    COLD_START_FOLLOWER_COUNT,
    DEFAULT_TIMEZONE,
    MIN_FORMAT_SHARE_FLOOR,
)


class StrategyRecommendRequest(BaseModel):
    """Input payload for deterministic strategy recommendations."""

    platform: PlatformEnum = Field(..., description="Target social media platform.")
    business_niche: BusinessNicheEnum = Field(..., description="Industry vertical niche.")
    campaign_goal: CampaignGoalEnum = Field(..., description="Primary campaign optimization goal.")
    follower_count: Optional[int] = Field(
        None,
        ge=0,
        description="Current account follower count. If null, cold-start prior of 10,000 is used.",
    )
    audience_timezone: str = Field(
        default=DEFAULT_TIMEZONE,
        description="Audience local timezone (IANA identifier, e.g. 'Africa/Cairo').",
    )
    top_k_windows: int = Field(
        default=5,
        ge=1,
        le=10,
        description="Number of peak timing windows to return (1..10).",
    )
    min_format_share: float = Field(
        default=MIN_FORMAT_SHARE_FLOOR,
        ge=0.10,
        le=0.30,
        description="Diversity floor for format allocation (0.10 <= x <= 0.30). Values < 0.10 are rejected.",
    )
    draft_caption: Optional[str] = Field(
        default=None,
        max_length=2200,
        description="Optional draft caption. If provided, hook metrics are derived from it.",
    )

    @field_validator("audience_timezone")
    @classmethod
    def validate_timezone(cls, v: str) -> str:
        try:
            zoneinfo.ZoneInfo(v)
            return v
        except Exception:
            raise ValueError(f"Invalid IANA timezone: '{v}'. Example: 'Africa/Cairo', 'UTC'.")


class OptimalWindowItem(BaseModel):
    """Ranked timing and format recommendation slot."""

    rank: int = Field(..., ge=1, le=10)
    day_of_week: int = Field(..., ge=0, le=6, description="0=Monday ... 6=Sunday")
    day_name: str = Field(...)
    hour_local: int = Field(..., ge=0, le=23)
    hour_utc: int = Field(..., ge=0, le=23)
    recommended_format: str = Field(...)
    predicted_score: float = Field(...)
    score_p10: float = Field(...)
    score_p90: float = Field(...)
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    lift_vs_grid_mean_pct: float = Field(...)

    @model_validator(mode="after")
    def validate_intervals(self) -> "OptimalWindowItem":
        # Check P10 <= predicted <= P90 (allowing small floating point epsilon)
        eps = 0.02
        if not (self.score_p10 - eps <= self.predicted_score <= self.score_p90 + eps):
            # Monotonic interval correction
            self.score_p10 = min(self.score_p10, self.predicted_score)
            self.score_p90 = max(self.score_p90, self.predicted_score)
        return self


class FormatSplitResponse(BaseModel):
    """Constrained format distribution."""

    reel: float = Field(..., ge=0.0, le=1.0)
    carousel: float = Field(..., ge=0.0, le=1.0)
    static: float = Field(..., ge=0.0, le=1.0)
    floor_applied: float = Field(...)
    sums_to_one: bool = Field(...)
    per_format_mean_score: Dict[str, float] = Field(...)

    @model_validator(mode="after")
    def validate_split_sum(self) -> "FormatSplitResponse":
        total = self.reel + self.carousel + self.static
        if not (0.99 <= total <= 1.01):
            raise ValueError(f"Format shares must sum to 1.0, got {total}")
        return self


class FeatureFamilyImportanceResponse(BaseModel):
    """TreeSHAP attributions aggregated into 5 canonical families."""

    method: str = Field(default="TreeSHAP mean |value|, normalized")
    timing: float = Field(..., ge=0.0, le=1.0)
    format: float = Field(..., ge=0.0, le=1.0)
    hook: float = Field(..., ge=0.0, le=1.0)
    hashtags: float = Field(..., ge=0.0, le=1.0)
    niche: float = Field(..., ge=0.0, le=1.0)

    @model_validator(mode="after")
    def validate_family_sum(self) -> "FeatureFamilyImportanceResponse":
        total = self.timing + self.format + self.hook + self.hashtags + self.niche
        if not (0.99 <= total <= 1.01):
            raise ValueError(f"Feature family shares must sum to 1.0, got {total}")
        return self


class HookRuleItem(BaseModel):
    """Actionable data-backed hook heuristic with bootstrap 95% CI."""

    rule_id: str
    feature: str
    condition: str
    direction: str
    mean_shap_effect: float
    ci95: List[float]
    n_support: int
    text: str


class DataProvenanceResponse(BaseModel):
    """Transparency telemetry regarding real data vs calibration."""

    training_rows_total: int
    observed_share: float
    calibrated_share: float
    tiers_used: List[str] = Field(default_factory=lambda: ["A", "B", "C"])
    saves_source_for_this_request: str = "mixed"


class StrategyWarningItem(BaseModel):
    code: str
    message: str


class StrategyRecommendResponse(BaseModel):
    """Full deterministic recommendation payload (spec §3.1)."""

    strategy_id: str = Field(..., description="Persistent UUID of this strategy.")
    inputs_echo: Dict[str, Any] = Field(...)
    objective: Dict[str, str] = Field(...)
    optimal_windows: List[OptimalWindowItem] = Field(...)
    format_split: FormatSplitResponse = Field(...)
    feature_family_importance: FeatureFamilyImportanceResponse = Field(...)
    hook_rules: List[HookRuleItem] = Field(...)
    data_provenance: DataProvenanceResponse = Field(...)
    warnings: List[StrategyWarningItem] = Field(default_factory=list)
    meta: MetaResponse = Field(...)

    @model_validator(mode="after")
    def validate_invariants(self) -> "StrategyRecommendResponse":
        # Invariant 1: optimal_windows sorted by rank ascending from 1
        ranks = [w.rank for w in self.optimal_windows]
        expected_ranks = list(range(1, len(self.optimal_windows) + 1))
        if ranks != expected_ranks:
            raise ValueError(f"Ranks must be contiguous ascending 1..{len(self.optimal_windows)}, got {ranks}")
        return self
