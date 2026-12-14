"""AdVisor Backend — SQLAlchemy Persistence Models.

Encodes the complete persistence schema defined in docs/04_system_architecture_and_specs.md §3.5.
Guarantees P6: Closed-loop logging of strategies and full 504-candidate prediction grids.
"""

from datetime import datetime, timezone
import uuid
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from backend.app.db.session import Base


def utc_now() -> datetime:
    """Helper for timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


class Strategy(Base):
    """Persisted publication strategy recommendations."""

    __tablename__ = "strategies"

    strategy_id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    platform = Column(String(50), nullable=False)
    business_niche = Column(String(50), nullable=False)
    campaign_goal = Column(String(50), nullable=False)
    follower_count_used = Column(Integer, nullable=False)
    audience_timezone = Column(String(50), nullable=False)
    model_version = Column(String(50), nullable=False)
    feature_schema_hash = Column(String(64), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    # Relationships
    predictions = relationship("Prediction", back_populates="strategy", cascade="all, delete-orphan")
    payload = relationship("StrategyPayload", back_populates="strategy", uselist=False, cascade="all, delete-orphan")
    blueprints = relationship("Blueprint", back_populates="strategy", cascade="all, delete-orphan")
    schedules = relationship("Schedule", back_populates="strategy", cascade="all, delete-orphan")
    actuals = relationship("Actual", back_populates="strategy", cascade="all, delete-orphan")


class Prediction(Base):
    """Full 504-candidate prediction grid evaluated by LightGBM.

    Stores all 504 evaluated candidate slots to support Phase 4 residual evaluation (P6).
    """

    __tablename__ = "predictions"

    prediction_id = Column(Integer, primary_key=True, autoincrement=True)
    strategy_id = Column(String(36), ForeignKey("strategies.strategy_id", ondelete="CASCADE"), nullable=False, index=True)
    rank = Column(Integer, nullable=True)
    day_of_week = Column(Integer, nullable=False)
    hour_local = Column(Integer, nullable=False)
    format = Column(String(20), nullable=False)
    predicted_score = Column(Float, nullable=False)
    score_p10 = Column(Float, nullable=False)
    score_p90 = Column(Float, nullable=False)
    confidence_score = Column(Float, nullable=False)

    strategy = relationship("Strategy", back_populates="predictions")


class StrategyPayload(Base):
    """Serialised JSON components of the strategy recommendation."""

    __tablename__ = "strategy_payloads"

    strategy_id = Column(String(36), ForeignKey("strategies.strategy_id", ondelete="CASCADE"), primary_key=True)
    format_split_json = Column(JSON, nullable=False)
    family_importance_json = Column(JSON, nullable=False)
    hook_rules_json = Column(JSON, nullable=False)
    provenance_json = Column(JSON, nullable=False)

    strategy = relationship("Strategy", back_populates="payload")


class Blueprint(Base):
    """Generated content blueprints (Phases 7 & 12)."""

    __tablename__ = "blueprints"

    blueprint_id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    strategy_id = Column(String(36), ForeignKey("strategies.strategy_id", ondelete="CASCADE"), nullable=False, index=True)
    slot_json = Column(JSON, nullable=False)
    topic = Column(String(500), nullable=False)
    language = Column(String(10), nullable=False)
    blueprint_json = Column(JSON, nullable=False)
    validation_json = Column(JSON, nullable=False)
    llm_model = Column(String(50), nullable=False)
    prompt_version = Column(String(20), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    strategy = relationship("Strategy", back_populates="blueprints")


class Schedule(Base):
    """Publishing calendars and pacing schedules (Phases 8 & 12)."""

    __tablename__ = "schedules"

    schedule_id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    strategy_id = Column(String(36), ForeignKey("strategies.strategy_id", ondelete="CASCADE"), nullable=False, index=True)
    horizon = Column(String(50), nullable=False)
    start_date = Column(DateTime(timezone=True), nullable=False)
    constraints_json = Column(JSON, nullable=False)
    summary_json = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    strategy = relationship("Strategy", back_populates="schedules")
    slots = relationship("ScheduleSlot", back_populates="schedule", cascade="all, delete-orphan")


class ScheduleSlot(Base):
    """Individual publication slot in a schedule."""

    __tablename__ = "schedule_slots"

    slot_id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    schedule_id = Column(String(36), ForeignKey("schedules.schedule_id", ondelete="CASCADE"), nullable=False, index=True)
    scheduled_at_utc = Column(DateTime(timezone=True), nullable=False)
    scheduled_at_local = Column(String(50), nullable=True)
    day_of_week = Column(Integer, nullable=True)
    format = Column(String(20), nullable=False)
    predicted_score = Column(Float, nullable=False)
    window_rank_source = Column(Integer, nullable=True)
    blueprint_id = Column(String(36), ForeignKey("blueprints.blueprint_id", ondelete="SET NULL"), nullable=True)
    status = Column(String(20), default="planned", nullable=False)

    schedule = relationship("Schedule", back_populates="slots")


class Actual(Base):
    """Observed post-publication outcomes (Phases 9 & 14)."""

    __tablename__ = "actuals"

    feedback_id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    strategy_id = Column(String(36), ForeignKey("strategies.strategy_id", ondelete="CASCADE"), nullable=False, index=True)
    slot_id = Column(String(36), nullable=True)
    observed_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    maturity_hours = Column(Integer, nullable=False)
    actuals_json = Column(JSON, nullable=False)
    actuals_source = Column(String(50), nullable=False)
    idempotency_key = Column(String(100), unique=True, nullable=False, index=True)
    response_json = Column(JSON, nullable=True)

    strategy = relationship("Strategy", back_populates="actuals")
    residuals = relationship("Residual", back_populates="actual", cascade="all, delete-orphan")


class Residual(Base):
    """Computed prediction residuals for closed-loop evaluation."""

    __tablename__ = "residuals"

    residual_id = Column(Integer, primary_key=True, autoincrement=True)
    feedback_id = Column(String(36), ForeignKey("actuals.feedback_id", ondelete="CASCADE"), nullable=False, index=True)
    objective = Column(String(50), nullable=False)
    actual_normalized = Column(Float, nullable=False)
    predicted_normalized = Column(Float, nullable=False)
    residual = Column(Float, nullable=False)
    within_p10_p90 = Column(Boolean, nullable=False)

    actual = relationship("Actual", back_populates="residuals")


class ContentPlan(Base):
    """Persisted weekly AI content plans generated from LightGBM strategy outputs."""

    __tablename__ = "content_plans"

    plan_id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    strategy_id = Column(String(36), nullable=True, index=True)
    platform = Column(String(50), nullable=False)
    business_niche = Column(String(50), nullable=False)
    campaign_goal = Column(String(50), nullable=False)
    audience_timezone = Column(String(50), default="Africa/Cairo", nullable=False)
    language = Column(String(10), default="en", nullable=False)
    brand_brief = Column(Text, nullable=True)
    generation_source = Column(String(30), default="groq", nullable=False)
    llm_model = Column(String(100), nullable=True)
    strategy_snapshot_json = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    posts = relationship(
        "ScheduledPost",
        back_populates="plan",
        cascade="all, delete-orphan",
        order_by="ScheduledPost.day_of_week, ScheduledPost.time_slot",
    )


class ScheduledPost(Base):
    """Editable 4-part creative blueprint post linked to a weekly ContentPlan & Calendar."""

    __tablename__ = "scheduled_posts"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    plan_id = Column(
        String(36),
        ForeignKey("content_plans.plan_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    platform = Column(String(30), nullable=False)  # instagram | tiktok | both
    format = Column(String(20), nullable=False)  # reel | carousel | static
    day_of_week = Column(Integer, nullable=False)  # 0=Monday .. 6=Sunday
    time_slot = Column(String(10), nullable=False)  # HH:MM (e.g. "20:00")
    scheduled_at = Column(String(50), nullable=False)  # ISO 8601 datetime string

    # 4-Part Creative Blueprint
    objective = Column(Text, nullable=False)
    hook_3s = Column(Text, nullable=False)
    visual_body = Column(Text, nullable=False)
    cta = Column(Text, nullable=False)

    # Ready-to-publish copy
    caption = Column(Text, nullable=False)
    hashtags = Column(JSON, nullable=False, default=list)

    # Workflow status & ML attribution
    status = Column(String(30), default="draft", nullable=False)
    ml_confidence_score = Column(Float, default=0.75, nullable=False)
    rationale = Column(Text, nullable=False)

    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    plan = relationship("ContentPlan", back_populates="posts")
