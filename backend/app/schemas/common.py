"""AdVisor Backend — Common Schemas & Enums.

Reference: docs/04_system_architecture_and_specs.md §2.1, §3.1.
"""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Optional
from pydantic import BaseModel, Field

from ml_engine.constants import (
    BusinessNiche,
    CampaignGoal,
    FormatType,
    Platform,
)


class PlatformEnum(str, Enum):
    INSTAGRAM = Platform.INSTAGRAM.value
    TIKTOK = Platform.TIKTOK.value


class BusinessNicheEnum(str, Enum):
    ECOMMERCE = BusinessNiche.ECOMMERCE.value
    RETAIL_ECOMMERCE = "retail_ecommerce"
    B2B_SAAS = BusinessNiche.B2B_SAAS.value
    FITNESS = BusinessNiche.FITNESS.value
    CREATORS = BusinessNiche.CREATORS.value


class CampaignGoalEnum(str, Enum):
    REACH_DISCOVERY = CampaignGoal.REACH_DISCOVERY.value
    ENGAGEMENT_SAVES = CampaignGoal.ENGAGEMENT_SAVES.value
    AUDIENCE_LOYALTY = CampaignGoal.AUDIENCE_LOYALTY.value


class FormatTypeEnum(str, Enum):
    REEL = FormatType.REEL.value
    CAROUSEL = FormatType.CAROUSEL.value
    STATIC = FormatType.STATIC.value


class MetaResponse(BaseModel):
    """Metadata envelope included in every API response."""

    request_id: str = Field(..., description="Unique correlation ID for tracing.")
    model_version: str = Field(..., description="Version of the active LightGBM ensemble.")
    feature_schema_hash: str = Field(..., description="Hash of the frozen 18-feature schema.")
    generated_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(),
        description="ISO 8601 UTC timestamp of response generation.",
    )


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: Optional[Dict[str, Any]] = None


class ErrorEnvelope(BaseModel):
    error: ErrorDetail
