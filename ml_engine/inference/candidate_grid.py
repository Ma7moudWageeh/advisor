"""AdVisor ML Engine — 504 Candidate Grid Generator.

Constructs exactly 24 hours x 7 days x 3 formats = 504 candidate slots
for a fixed (platform, business_niche, follower_count) request.
Scores candidates using K=10 bagged LightGBM models + P10/P90 quantile heads.
Reference: docs/04_system_architecture_and_specs.md §2.2 (Stage 8), §3.1.
"""

from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd

from ml_engine.constants import (
    DEFAULT_TIMEZONE,
    FEATURE_COLUMNS,
    FormatType,
    GRID_DAYS,
    GRID_FORMATS,
    GRID_HOURS,
    GRID_TOTAL_CANDIDATES,
    Platform,
)
from ml_engine.encoding.target_encoder import SmoothedOofTargetEncoder
from ml_engine.preprocessing.feature_builder import FeatureBuilder
from ml_engine.preprocessing.hook_extractor import HookExtractor
from ml_engine.training.train_objective import ObjectiveEnsemble

DAY_NAMES = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
]


class CandidateGrid:
    """Generates and scores the canonical 504-slot candidate grid."""

    # Default niche-platform baseline linguistic medians when draft_caption is absent
    DEFAULT_LINGUISTIC_MEDIANS: Dict[str, float] = {
        "hook_length_chars": 48.0,
        "hook_word_count": 8.0,
        "hook_has_number": 0.0,
        "hook_has_question": 0.0,
        "hook_has_exclamation": 0.0,
        "total_caption_words": 38.0,
        "hashtag_count": 5.0,
        "hashtag_density": 0.13,
    }

    @classmethod
    def build_grid_dataframe(
        cls,
        platform: str,
        business_niche: str,
        follower_count: int,
        audience_timezone: str = DEFAULT_TIMEZONE,
        draft_caption: Optional[str] = None,
    ) -> pd.DataFrame:
        """
        [WHAT IT DOES]: Constructs the canonical 504 candidate publication slots (7 days x 24 hours x 3 formats).
        [CASE STUDY / EXAMPLE]: (instagram, fitness, 12500) -> generates 504 candidate rows holding hook text constant at medians.
        [DEFENSE POINT]: Principle P1 (Code Calculates) - Explores every possible publication time slot deterministically.
        [SPEAKER CUE (بالعربي)]: بنولد شبكة من 504 فتحة نشر (7 أيام في 24 ساعة في 3 أشكال ميديا) وبنثبت الكابشن عشان نقيس تأثير الوقت والشكل بس.
        """
        formats = [FormatType.REEL.value, FormatType.CAROUSEL.value, FormatType.STATIC.value]

        # Extract linguistic metrics if user provided a draft, else use frozen medians
        if draft_caption and str(draft_caption).strip():
            linguistic_metrics = HookExtractor.extract_metrics(str(draft_caption).strip())
        else:
            linguistic_metrics = cls.DEFAULT_LINGUISTIC_MEDIANS

        rows: List[Dict[str, Any]] = []

        # Deterministic ordering: 7 days (0..6) -> 24 hours (0..23) -> 3 formats = 504 combinations
        for dow in range(GRID_DAYS):
            is_weekend = 1.0 if dow in (5, 6) else 0.0
            sin_dow = round(np.sin(2.0 * np.pi * dow / 7.0), 6)
            cos_dow = round(np.cos(2.0 * np.pi * dow / 7.0), 6)

            for hour in range(GRID_HOURS):
                sin_hour = round(np.sin(2.0 * np.pi * hour / 24.0), 6)
                cos_hour = round(np.cos(2.0 * np.pi * hour / 24.0), 6)

                for fmt in formats:
                    slot_dict = {
                        "platform": platform,
                        "business_niche": business_niche,
                        "follower_count": follower_count,
                        "audience_timezone": audience_timezone,
                        "day_of_week": dow,
                        "day_name": DAY_NAMES[dow],
                        "hour_local": hour,
                        "format_type": fmt,
                        # Cyclical indicators
                        "sin_hour": sin_hour,
                        "cos_hour": cos_hour,
                        "sin_dow": sin_dow,
                        "cos_dow": cos_dow,
                        "is_weekend": is_weekend,
                        # Linguistic indicators (held constant to isolate timing & format)
                        "hook_length_chars": linguistic_metrics["hook_length_chars"],
                        "hook_word_count": linguistic_metrics["hook_word_count"],
                        "hook_has_number": linguistic_metrics["hook_has_number"],
                        "hook_has_question": linguistic_metrics["hook_has_question"],
                        "hook_has_exclamation": linguistic_metrics["hook_has_exclamation"],
                        "total_caption_words": linguistic_metrics["total_caption_words"],
                        "hashtag_count": linguistic_metrics["hashtag_count"],
                        "hashtag_density": linguistic_metrics["hashtag_density"],
                    }
                    rows.append(slot_dict)

        df = pd.DataFrame(rows)
        # Assert grid size matches 504 candidates invariant
        assert len(df) == GRID_TOTAL_CANDIDATES, f"Grid must be exactly {GRID_TOTAL_CANDIDATES}, got {len(df)}"
        return df

    @classmethod
    def evaluate_grid(
        cls,
        grid_df: pd.DataFrame,
        ensemble: ObjectiveEnsemble,
        target_encoder: SmoothedOofTargetEncoder,
        top_k: int = 5,
    ) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """
        [WHAT IT DOES]: Scores all 504 candidate slots across K=10 bagged models and calculates top-k selection frequencies.
        [CASE STUDY / EXAMPLE]: 504 candidates evaluated by 10 models -> outputs predictions, P10/P90 intervals, and bagging consensus frequencies.
        [DEFENSE POINT]: Confidence score is backed by ensemble vote agreement rather than single-model overconfidence.
        [SPEAKER CUE (بالعربي)]: بنقيم الـ 504 فتحة بالعشر موديلات، وبنحسب تردد الفتحة في المراكز الأولى عشان نطلع درجة الثقة الحقيقية.
        """
        df_work = grid_df.copy()
        df_work["niche_te"] = target_encoder.transform(df_work["business_niche"])

        # Transform to exact 18-column matrix X
        X = FeatureBuilder.transform_dataframe(df_work)

        # Predict with bagged ensemble
        preds = ensemble.predict(X)
        mean_scores = preds["mean"]
        p10_scores = preds["p10"]
        p90_scores = preds["p90"]
        bag_preds = preds["bag_preds"]  # shape (504, K)

        df_work["predicted_score"] = mean_scores
        df_work["score_p10"] = p10_scores
        df_work["score_p90"] = p90_scores

        # Calculate top-k frequency across the K bags:
        # For each bag, find indices of the top_k slots; count frequency of each slot
        k_bags = bag_preds.shape[1]
        top_k_counts = np.zeros(len(df_work))

        for b in range(k_bags):
            bag_column = bag_preds[:, b]
            # argsort descending, pick top_k indices
            top_indices = np.argsort(-bag_column)[:top_k]
            top_k_counts[top_indices] += 1

        df_work["top_k_frequency"] = np.round(top_k_counts / float(k_bags), 4)

        return df_work, X
