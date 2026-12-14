"""AdVisor Backend — Scheduler Request & Response Schemas.

Encodes the API contract and invariants for POST /api/v1/scheduler/plan.
Reference: docs/04_system_architecture_and_specs.md §3.3.
"""

from datetime import date
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator

from backend.app.schemas.common import MetaResponse


class HorizonEnum(str, Enum):
    WEEKLY = "weekly"
    MONTHLY = "monthly"


class SchedulerConstraints(BaseModel):
    """Scheduling constraints and guardrails."""

    min_gap_hours: int = Field(
        default=12,
        ge=0,
        le=72,
        description="Minimum gap in hours between consecutive scheduled posts.",
    )
    max_posts_per_day: int = Field(
        default=1,
        ge=1,
        le=3,
        description="Maximum posts allowed on any single calendar day.",
    )
    blackout_dates: List[str] = Field(
        default_factory=list,
        description="List of dates (YYYY-MM-DD) to exclude from scheduling.",
    )
    allowed_days: List[int] = Field(
        default_factory=lambda: [0, 1, 2, 3, 4, 5, 6],
        description="Allowed days of week (0=Monday ... 6=Sunday).",
    )

    @field_validator("allowed_days")
    @classmethod
    def validate_allowed_days(cls, v: List[int]) -> List[int]:
        if not v:
            raise ValueError("allowed_days cannot be empty.")
        for d in v:
            if not (0 <= d <= 6):
                raise ValueError(f"Day {d} invalid; must be between 0 and 6.")
        return sorted(list(set(v)))


class SchedulePlanRequest(BaseModel):
    """Input payload for generating a deterministic publishing schedule."""

    strategy_id: str = Field(..., description="Parent strategy UUID.")
    horizon: HorizonEnum = Field(
        default=HorizonEnum.WEEKLY,
        description="Planning horizon ('weekly' = 1 week, 'monthly' = 4 weeks).",
    )
    start_date: str = Field(
        ...,
        description="Start date for calendar schedule in YYYY-MM-DD format.",
    )
    posts_per_week: int = Field(
        default=5,
        ge=1,
        le=21,
        description="Target number of posts per week.",
    )
    blueprint_ids: List[str] = Field(
        default_factory=list,
        description="Optional list of blueprint UUIDs to assign to slots.",
    )
    constraints: SchedulerConstraints = Field(
        default_factory=SchedulerConstraints,
        description="Spacing and day constraints.",
    )

    @field_validator("start_date")
    @classmethod
    def validate_start_date(cls, v: str) -> str:
        try:
            date.fromisoformat(v)
            return v
        except Exception:
            raise ValueError(f"Invalid start_date '{v}'. Must be YYYY-MM-DD.")


class ScheduledSlotResponse(BaseModel):
    """An individual allocated publication slot."""

    slot_id: str = Field(...)
    scheduled_at_local: str = Field(..., description="Local audience ISO 8601 timestamp with offset.")
    scheduled_at_utc: str = Field(..., description="UTC ISO 8601 timestamp.")
    day_of_week: int = Field(..., ge=0, le=6)
    format: str = Field(...)
    window_rank_source: int = Field(..., description="Rank of candidate window used.")
    predicted_score: float = Field(...)
    blueprint_id: Optional[str] = Field(None, description="Linked blueprint UUID, if assigned.")
    status: str = Field(default="planned")


class ScheduleSummaryResponse(BaseModel):
    """Target vs achieved format distribution telemetry."""

    total_slots: int
    target_split: Dict[str, float]
    achieved_split: Dict[str, float]
    split_max_abs_error: float


class UnfilledSlotResponse(BaseModel):
    """Slots that could not be assigned due to strict constraint satisfaction."""

    target_date: Optional[str] = None
    format: str
    reason: str


class ScheduleExportResponse(BaseModel):
    ics_url: str


class SchedulePublishingResponse(BaseModel):
    mode: str = "manual_export"
    auto_publish_enabled: bool = False


class SchedulePlanResponse(BaseModel):
    """Full deterministic schedule plan payload conforming to spec §3.3."""

    schedule_id: str = Field(...)
    strategy_id: str = Field(...)
    horizon: str = Field(...)
    timezone: str = Field(...)
    slots: List[ScheduledSlotResponse] = Field(...)
    summary: ScheduleSummaryResponse = Field(...)
    unfilled_slots: List[UnfilledSlotResponse] = Field(default_factory=list)
    export: ScheduleExportResponse = Field(...)
    publishing: SchedulePublishingResponse = Field(default_factory=SchedulePublishingResponse)
    meta: MetaResponse = Field(...)
