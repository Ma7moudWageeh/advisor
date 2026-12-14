"""AdVisor ML Engine — Pre-Publication Feature Builder.

Constructs the frozen 18-column predictor matrix X strictly adhering to
Zero Data Leakage (Principle P3) and FEATURE_COLUMNS allow-list.
Reference: docs/04_system_architecture_and_specs.md §0 (P3), §2.4, §3.1.
"""

from typing import Dict, List, Optional, Union
import pandas as pd

from ml_engine.constants import (
    DEFAULT_TIMEZONE,
    FEATURE_COLUMNS,
    FormatType,
    Platform,
    PROHIBITED_POST_PUB_COLUMNS,
)
from ml_engine.preprocessing.hook_extractor import HookExtractor
from ml_engine.preprocessing.timezone_utils import extract_temporal_features


class FeatureLeakageError(Exception):
    """Raised if any post-publication signal is detected in predictor matrix X."""
    pass


class FeatureBuilder:
    """Orchestrates temporal, linguistic, and format feature extraction to build X."""

    ALLOWED_COLUMNS = list(FEATURE_COLUMNS)

    @classmethod
    def build_features_for_row(
        cls,
        row: Union[pd.Series, Dict[str, Union[str, int, float]]],
        tz_name: str = DEFAULT_TIMEZONE,
        niche_te_val: float = 0.0,
    ) -> Dict[str, float]:
        """
        [WHAT IT DOES]: Transforms a raw post or grid candidate slot into the exact 18 pre-publication feature values.
        [CASE STUDY / EXAMPLE]: Raw post Series -> returns dict with exactly 18 keys (niche_te, sin_hour, is_reel, etc.).
        [DEFENSE POINT]: Principle P3 (Zero Leakage) - strictly filters out likes, comments, reach, views, and saves.
        [SPEAKER CUE (بالعربي)]: الدالة دي بتحول البوست الواحد لـ 18 رقم جاهزين للموديل، وبتحظر تماماً أي داتا بتظهر بعد النشر.
        """
        # Check leakage in input: ensure allow-list does not contain post-publication signals
        for prohibited in PROHIBITED_POST_PUB_COLUMNS:
            if prohibited in row and prohibited in cls.ALLOWED_COLUMNS:
                raise FeatureLeakageError(
                    f"CRITICAL LEAKAGE: Prohibited signal '{prohibited}' cannot be in FEATURE_COLUMNS!"
                )

        # 1. Temporal cyclical indicators (sin/cos of hour and day of week)
        timestamp = row.get("post_timestamp", "2023-01-01T12:00:00+00:00")
        temporal = extract_temporal_features(timestamp, tz_name=tz_name)

        # If day_of_week and hour were explicitly passed (e.g. during 504 grid search):
        if "hour_local" in row:
            temporal["sin_hour"] = round(row.get("sin_hour", temporal["sin_hour"]), 6)
            temporal["cos_hour"] = round(row.get("cos_hour", temporal["cos_hour"]), 6)
        if "dow_local" in row:
            temporal["sin_dow"] = round(row.get("sin_dow", temporal["sin_dow"]), 6)
            temporal["cos_dow"] = round(row.get("cos_dow", temporal["cos_dow"]), 6)
            temporal["is_weekend"] = float(row.get("is_weekend", temporal["is_weekend"]))

        # 2. Format one-hot indicators (mutually exclusive across Reel, Carousel, Static)
        fmt = str(row.get("format_type", "static")).lower().strip()
        is_reel = 1.0 if fmt in ("reel", FormatType.REEL.value) else 0.0
        is_carousel = 1.0 if fmt in ("carousel", FormatType.CAROUSEL.value) else 0.0
        is_static_image = 1.0 if fmt in ("static", "static_image", FormatType.STATIC.value) else 0.0

        # 3. Linguistic hook & caption indicators (extracted from caption text)
        caption = str(row.get("caption", "") or "")
        hashtags = row.get("hashtag_list", None)
        linguistic = HookExtractor.extract_metrics(caption, hashtags)

        # 4. Platform indicator (1.0 for TikTok, 0.0 for Instagram)
        plat = str(row.get("platform", "instagram")).lower().strip()
        is_tiktok = 1.0 if plat in ("tiktok", Platform.TIKTOK.value) else 0.0

        # 5. Business Niche Target Encoding (smoothed out-of-fold average)
        niche_te = float(row.get("niche_te", niche_te_val) or 0.0)

        # Construct feature dictionary strictly matching allow-list
        features = {
            "niche_te": niche_te,
            "sin_hour": temporal["sin_hour"],
            "cos_hour": temporal["cos_hour"],
            "sin_dow": temporal["sin_dow"],
            "cos_dow": temporal["cos_dow"],
            "is_weekend": temporal["is_weekend"],
            "is_reel": is_reel,
            "is_carousel": is_carousel,
            "is_static_image": is_static_image,
            "hook_length_chars": linguistic["hook_length_chars"],
            "hook_word_count": linguistic["hook_word_count"],
            "hook_has_number": linguistic["hook_has_number"],
            "hook_has_question": linguistic["hook_has_question"],
            "hook_has_exclamation": linguistic["hook_has_exclamation"],
            "total_caption_words": linguistic["total_caption_words"],
            "hashtag_count": linguistic["hashtag_count"],
            "hashtag_density": linguistic["hashtag_density"],
            "is_tiktok": is_tiktok,
        }

        return features

    @classmethod
    def transform_dataframe(
        cls,
        df: pd.DataFrame,
        tz_name: str = DEFAULT_TIMEZONE,
    ) -> pd.DataFrame:
        """
        [WHAT IT DOES]: Transforms a pandas DataFrame of posts into the frozen 18-column predictor matrix X.
        [CASE STUDY / EXAMPLE]: Input DataFrame with 504 rows -> returns shape (504, 18) conforming to FEATURE_COLUMNS.
        [DEFENSE POINT]: Principle P3 - Rigorous assertion verifies zero leaked post-publication columns exist in output.
        [SPEAKER CUE (بالعربي)]: بتحول الجدول كله لمصفوفة X بحجم 18 عمود بس، وبتتأكد بالـ Set Intersection إن مفيش عمود مسرّب.
        """
        records = [
            cls.build_features_for_row(row, tz_name=tz_name)
            for _, row in df.iterrows()
        ]
        feat_df = pd.DataFrame(records, index=df.index)

        # Assert strict column allow-list order and completeness
        feat_df = feat_df[list(cls.ALLOWED_COLUMNS)]

        # Zero leakage check: intersection with prohibited signals must be completely empty
        leaked_cols = set(feat_df.columns).intersection(set(PROHIBITED_POST_PUB_COLUMNS))
        if leaked_cols:
            raise FeatureLeakageError(
                f"CRITICAL LEAKAGE DETECTED in matrix X: {leaked_cols}"
            )

        return feat_df
