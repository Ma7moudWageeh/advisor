"""AdVisor Backend — Pydantic Schemas for AI Content Plans, Editable Posts & Calendar Queue."""

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


DAY_NAMES = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
]

PostPlatform = Literal["instagram", "tiktok", "both"]
PostFormat = Literal["reel", "carousel", "static"]
PostStatus = Literal["draft", "edited", "approved", "scheduled", "published_queued"]
ContentLanguage = Literal["en", "ar"]


class ContentPlanGenerateRequest(BaseModel):
    """Request payload to generate a 5–7 post weekly content plan from ML strategy output."""

    strategy_id: Optional[str] = Field(
        default=None,
        description="Optional persisted strategy_id; if provided and windows omitted, loaded from DB.",
    )
    platform: Literal["instagram", "tiktok"] = Field(default="instagram")
    business_niche: str = Field(default="ecommerce")
    campaign_goal: str = Field(default="engagement_saves")
    audience_timezone: str = Field(default="Africa/Cairo")
    top_windows: List[Dict[str, Any]] = Field(default_factory=list)
    format_split: Dict[str, float] = Field(
        default_factory=lambda: {"reel": 0.45, "carousel": 0.40, "static": 0.15}
    )
    feature_importance_families: Dict[str, float] = Field(default_factory=dict)
    hook_rules: List[Dict[str, Any]] = Field(default_factory=list)
    brand_brief: Optional[str] = Field(
        default=None,
        max_length=1500,
        description="Optional brand voice, product/offer, or topic focus.",
    )
    language: ContentLanguage = Field(default="en")
    num_posts: int = Field(default=6, ge=5, le=7)


class ScheduledPostResponse(BaseModel):
    """Serialized 4-part blueprint post inside a content plan or calendar."""

    id: str
    plan_id: str
    platform: str
    format: str
    day_of_week: int
    day_name: str
    time_slot: str
    scheduled_at: str
    objective: str
    hook_3s: str
    visual_body: str
    cta: str
    caption: str
    hashtags: List[str]
    status: str
    ml_confidence_score: float
    rationale: str
    created_at: str
    updated_at: str


class ContentPlanResponse(BaseModel):
    """Complete weekly content plan with persisted editable posts."""

    plan_id: str
    strategy_id: Optional[str] = None
    platform: str
    business_niche: str
    campaign_goal: str
    audience_timezone: str
    language: str
    brand_brief: Optional[str] = None
    generation_source: str
    llm_model: Optional[str] = None
    created_at: str
    updated_at: str
    posts: List[ScheduledPostResponse]


class PostUpdateRequest(BaseModel):
    """Inline edit payload for PATCH /api/v1/content-plan/posts/{post_id}."""

    platform: Optional[PostPlatform] = None
    format: Optional[PostFormat] = None
    day_of_week: Optional[int] = Field(default=None, ge=0, le=6)
    time_slot: Optional[str] = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    scheduled_at: Optional[str] = None
    objective: Optional[str] = Field(default=None, min_length=3, max_length=1000)
    hook_3s: Optional[str] = Field(default=None, min_length=3, max_length=300)
    visual_body: Optional[str] = Field(default=None, min_length=3, max_length=4000)
    cta: Optional[str] = Field(default=None, min_length=2, max_length=500)
    caption: Optional[str] = Field(default=None, min_length=3, max_length=3000)
    hashtags: Optional[List[str]] = None
    status: Optional[PostStatus] = None

    @field_validator("hashtags")
    @classmethod
    def normalize_hashtags(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        if v is None:
            return None
        cleaned: List[str] = []
        for tag in v:
            t = tag.strip()
            if not t:
                continue
            if not t.startswith("#"):
                t = f"#{t}"
            cleaned.append(t)
        return cleaned


class PostRegenerateRequest(BaseModel):
    """Payload to regenerate a single post with optional custom instruction."""

    instruction: Optional[str] = Field(default=None, max_length=600)
    language: Optional[ContentLanguage] = None


class CalendarScheduleRequest(BaseModel):
    """Commits approved or selected posts into the Content Calendar & publishing queue."""

    plan_id: Optional[str] = None
    post_ids: Optional[List[str]] = None
    approve_all: bool = Field(
        default=False,
        description="If true, approves and schedules all posts in the target plan.",
    )
    queue_status: Literal["scheduled", "published_queued"] = Field(default="scheduled")


class CalendarScheduleResponse(BaseModel):
    """Confirmation payload after committing posts to the calendar."""

    plan_id: str
    scheduled_count: int
    posts: List[ScheduledPostResponse]


class CalendarPostsResponse(BaseModel):
    """List of posts currently scheduled in the Content Calendar."""

    plan_id: Optional[str] = None
    total: int
    posts: List[ScheduledPostResponse]


class AutomationQueueItem(BaseModel):
    """Single platform-targeted publishing job for downstream automation workers."""

    queue_item_id: str
    post_id: str
    plan_id: str
    target_platform: Literal["instagram", "tiktok"]
    cross_posted: bool
    format: str
    day_of_week: int
    day_name: str
    time_slot: str
    scheduled_at: str
    status: str
    ml_confidence_score: float
    rationale: str
    blueprint: Dict[str, Any]


class AutomationQueueResponse(BaseModel):
    """Multi-platform publishing queue JSON contract."""

    schema_version: str = "2.0-publishing-queue"
    generated_at: str
    plan_id: Optional[str] = None
    total_queued: int
    platforms: List[str]
    queue: List[AutomationQueueItem]
