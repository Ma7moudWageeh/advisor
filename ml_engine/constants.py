"""AdVisor ML Engine — Core Architectural Constants & Allow-Lists.

Single source of truth for the frozen 18 pre-publication feature matrix,
canonical business enums, sample weights, and data tier sources.
Reference: docs/04_system_architecture_and_specs.md §0, §2.4, §3.
"""

from enum import Enum
from typing import Final, Tuple

# ==============================================================================
# 1. THE FROZEN 18 PRE-PUBLICATION FEATURES (ALLOW-LIST)
# Strict Zero Data Leakage Enforcement (Principle P3)
# [DEFENSE POINT]: Exactly 18 features available before publishing. No post-publish signals allowed.
# [SPEAKER CUE (بالعربي)]: دي قائمة الـ 18 Feature الوحيدين المسموح للموديل يشوفهم قبل النشر، أي حاجة تانية ممنوعة لمنع الـ Data Leakage.
# ==============================================================================

FEATURE_COLUMNS: Final[Tuple[str, ...]] = (
    # Business Niche Smoothed Target Encoding (1)
    "niche_te",
    # Local-Timezone Cyclical & Weekend Indicators (5)
    # sin/cos transformations map circular 24h & 7d time so hour 23 and hour 0 are close neighbors
    "sin_hour",
    "cos_hour",
    "sin_dow",
    "cos_dow",
    "is_weekend",
    # One-Hot Format Indicators (3)
    "is_reel",
    "is_carousel",
    "is_static_image",
    # Linguistic Hook & Caption Features (8)
    "hook_length_chars",
    "hook_word_count",
    "hook_has_number",
    "hook_has_question",
    "hook_has_exclamation",
    "total_caption_words",
    "hashtag_count",
    "hashtag_density",
    # Platform Indicator (1)
    "is_tiktok",
)

# Strictly Prohibited Columns in Predictor Matrix X (Post-Publication Signals)
# [DEFENSE POINT]: Principle P3 - Signals created AFTER publishing cannot enter X.
# [SPEAKER CUE (بالعربي)]: الأعمدة دي بتحصل بعد نشر البوست، عشان كدة محظورة تماماً من دخول مصفوفة التدريب X.
PROHIBITED_POST_PUB_COLUMNS: Final[Tuple[str, ...]] = (
    "likes",
    "comments",
    "shares",
    "saves",
    "reach",
    "impressions",
    "views",
)

# Feature Families for TreeSHAP Attribution (Sum to 1.0)
FEATURE_FAMILIES: Final[dict[str, list[str]]] = {
    "timing": ["sin_hour", "cos_hour", "sin_dow", "cos_dow", "is_weekend"],
    "format": ["is_reel", "is_carousel", "is_static_image"],
    "hook": [
        "hook_length_chars",
        "hook_word_count",
        "hook_has_number",
        "hook_has_question",
        "hook_has_exclamation",
    ],
    "hashtags": ["hashtag_count", "hashtag_density", "total_caption_words"],
    "niche": ["niche_te", "is_tiktok"],
}

# ==============================================================================
# 2. CANONICAL ENUMS
# ==============================================================================


class Platform(str, Enum):
    """
    [WHAT IT DOES]: Enumerates supported social media platforms for targeted optimization.
    [CASE STUDY / EXAMPLE]: "instagram" -> maps is_tiktok=0.0; "tiktok" -> maps is_tiktok=1.0.
    [DEFENSE POINT]: Enforces strict type contract across ingestion, training, and API schemas.
    [SPEAKER CUE (بالعربي)]: الـ Enum ده بيحدد المنصات المدعومة (إنستجرام وتيك توك) لمنع كتابة أسماء غير معرفة.
    """

    INSTAGRAM = "instagram"
    TIKTOK = "tiktok"


class BusinessNiche(str, Enum):
    """
    [WHAT IT DOES]: Enumerates verified business industry verticals for baseline target encoding.
    [CASE STUDY / EXAMPLE]: "ecommerce" -> pulls e-commerce specific smoothed target encoding value.
    [DEFENSE POINT]: Isolates distinct engagement dynamics across disparate commercial domains.
    [SPEAKER CUE (بالعربي)]: بيحدد مجالات العمل الـ 4، وكل مجال ليه متوسط استجابة مختلف في التارجت إنكودينج.
    """

    ECOMMERCE = "ecommerce"
    B2B_SAAS = "b2b_saas"
    FITNESS = "fitness"
    CREATORS = "creators"


class CampaignGoal(str, Enum):
    """
    [WHAT IT DOES]: Maps high-level campaign marketing objectives to independent LightGBM ensembles (P4).
    [CASE STUDY / EXAMPLE]: "engagement_saves" routes to S_save ensemble; "reach_discovery" to S_reach ensemble.
    [DEFENSE POINT]: Principle P4 - 3 independent objective models, never a blended single loss function.
    [SPEAKER CUE (بالعربي)]: كل هدف تسويقي بيوجه الطلب لموديل LightGBM مستقل تماماً بدون خلط أهداف.
    """

    REACH_DISCOVERY = "reach_discovery"
    ENGAGEMENT_SAVES = "engagement_saves"
    AUDIENCE_LOYALTY = "audience_loyalty"


class FormatType(str, Enum):
    """
    [WHAT IT DOES]: Standardizes media content format types for one-hot encoding in feature matrix X.
    [CASE STUDY / EXAMPLE]: "reel" -> is_reel=1.0, is_carousel=0.0, is_static_image=0.0.
    [DEFENSE POINT]: Ensures 100% mutual exclusivity across format one-hot indicators.
    [SPEAKER CUE (بالعربي)]: بيمثل أشكال المحتوى التلاتة، وبيتحول لـ One-Hot Encoding في المصفوفة X.
    """

    REEL = "reel"
    CAROUSEL = "carousel"
    STATIC = "static"


class TargetMetric(str, Enum):
    """
    [WHAT IT DOES]: Names the continuous target metric variables calculated from post outcomes.
    [CASE STUDY / EXAMPLE]: S_reach = ln(1 + Reach/(Followers+1)), S_save = Saves/(Likes+Saves+10).
    [DEFENSE POINT]: Single source of truth for target columns to prevent target naming drift.
    [SPEAKER CUE (بالعربي)]: المسميات الرسمية لأهداف الموديل المستمرة اللي بنعملها Normalization وندرب عليها.
    """

    S_REACH = "S_reach"
    S_SAVE = "S_save"
    S_LOYALTY = "S_loyalty"


# Goal to Target Formula Mapping
GOAL_TO_TARGET_MAP: Final[dict[CampaignGoal, TargetMetric]] = {
    CampaignGoal.REACH_DISCOVERY: TargetMetric.S_REACH,
    CampaignGoal.ENGAGEMENT_SAVES: TargetMetric.S_SAVE,
    CampaignGoal.AUDIENCE_LOYALTY: TargetMetric.S_LOYALTY,
}

# ==============================================================================
# 3. SAMPLE WEIGHTS & DATA PROVENANCE (P5)
# [DEFENSE POINT]: Principle P5 - Ground truth observed records receive weight 1.0; calibrated receive 0.5.
# [SPEAKER CUE (بالعربي)]: الداتا الحقيقية بالكامل وزنها 1.0، والداتا اللي عايرناها رياضياً وزنها 0.5 عشان الموديل يركز على الحقيقة أكتر.
# ==============================================================================

WEIGHT_OBSERVED: Final[float] = 1.0  # Sample weight for true ground-truth saves/reach (Tier A & B)
WEIGHT_CALIBRATED: Final[float] = 0.5  # Sample weight for imputed/calibrated records (Tier C)

SOURCE_TIER_A: Final[str] = "instagram_insights"  # Real 119-post export anchor
SOURCE_TIER_B: Final[str] = "tiktok_public"        # Verified TikTok corpus
SOURCE_TIER_C: Final[str] = "instagram_public"     # Public Instagram metadata

METRIC_SOURCE_OBSERVED: Final[str] = "observed"
METRIC_SOURCE_CALIBRATED: Final[str] = "calibrated"

# ==============================================================================
# 4. GRID SEARCH & INFERENCE PARAMETERS
# ==============================================================================

GRID_HOURS: Final[int] = 24
GRID_DAYS: Final[int] = 7
GRID_FORMATS: Final[int] = 3
GRID_TOTAL_CANDIDATES: Final[int] = GRID_HOURS * GRID_DAYS * GRID_FORMATS  # Exactly 504 slots

DEFAULT_TIMEZONE: Final[str] = "Africa/Cairo"
COLD_START_FOLLOWER_COUNT: Final[int] = 10000
MIN_FORMAT_SHARE_FLOOR: Final[float] = 0.10  # Minimum 10% media diversity floor

FOLLOWER_BUCKETS: Final[Tuple[str, ...]] = (
    "<10k",
    "10k-100k",
    "100k-1M",
    ">1M",
)
