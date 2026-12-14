"""AdVisor ML Engine — Optimal Window Ranker & Confidence Estimator.

Sorts scored candidate slots descending by predicted score,
derives lift vs grid mean, UTC hour conversion, and computes confidence score.
Reference: docs/04_system_architecture_and_specs.md §0.1 (D4, D5), §2.2 (Stage 8), §3.1.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List
import numpy as np
import pandas as pd
import zoneinfo

from ml_engine.constants import FormatType, Platform


class WindowRanker:
    """Ranks publication windows, calculates confidence score, and determines lift."""

    @classmethod
    def rank_top_windows(
        cls,
        scored_grid_df: pd.DataFrame,
        top_k: int = 5,
        audience_timezone: str = "Africa/Cairo",
    ) -> List[Dict[str, Any]]:
        """
        [WHAT IT DOES]: Sorts the 504 scored slots descending, computes confidence scores, percentage lift, and UTC hours.
        [CASE STUDY / EXAMPLE]: Top ranked slot -> returns rank=1, day="Thursday", hour_local=20, hour_utc=18, lift=+38.5%, confidence=0.82.
        [DEFENSE POINT]: Principle P1 - Confidence is a mathematical combination of bagging agreement (60%) and interval sharpness (40%).
        [SPEAKER CUE (بالعربي)]: بنرتب أفضل نوافذ نشر تنازلياً، ونحسب نسبة التحسن مقارنة بمتوسط الأسبوع ودرجة ثقة رياضية بحتة.
        """
        df = scored_grid_df.copy()

        grid_mean = float(df["predicted_score"].mean())
        abs_grid_mean = max(0.01, abs(grid_mean))

        # Prediction interval width: P90 - P10 represents epistemic uncertainty
        interval_widths = df["score_p90"] - df["score_p10"]
        min_w = float(interval_widths.min())
        max_w = float(interval_widths.max())
        spread = max(1e-6, max_w - min_w)
        normalized_widths = (interval_widths - min_w) / spread

        # Confidence Score formula: 60% ensemble agreement frequency + 40% interval sharpness (1 - normalized width)
        raw_confidence = (0.6 * df["top_k_frequency"]) + (0.4 * (1.0 - normalized_widths))
        confidence = np.clip(raw_confidence, 0.0, 1.0)

        # Platform-specific sparse support check: TikTok static has little training support, capped at 0.5
        sparse_mask = (df["platform"] == Platform.TIKTOK.value) & (df["format_type"] == FormatType.STATIC.value)
        confidence = np.where(sparse_mask, np.minimum(confidence, 0.5), confidence)

        df["confidence_score"] = np.round(confidence, 2)
        df["lift_vs_grid_mean_pct"] = np.round(
            ((df["predicted_score"] - grid_mean) / abs_grid_mean) * 100.0, 1
        )

        # Sort descending by predicted score, tie break by confidence score
        df_sorted = df.sort_values(
            by=["predicted_score", "confidence_score", "hour_local"],
            ascending=[False, False, True],
        ).reset_index(drop=True)

        top_candidates = df_sorted.head(top_k)
        ranked_windows: List[Dict[str, Any]] = []

        # Resolve UTC hours
        try:
            tz = zoneinfo.ZoneInfo(audience_timezone)
        except Exception:
            tz = zoneinfo.ZoneInfo("Africa/Cairo")

        base_year = 2026
        # 2026-01-05 is a Monday (weekday 0)
        base_monday = datetime(base_year, 1, 5, 0, 0, 0)

        for rank_idx, row in top_candidates.iterrows():
            dow = int(row["day_of_week"])
            hour_local = int(row["hour_local"])

            # Compute UTC hour for that local hour
            local_dt = datetime(base_year, 1, 5 + dow, hour_local, 0, 0, tzinfo=tz)
            hour_utc = local_dt.astimezone(timezone.utc).hour

            window_dict = {
                "rank": int(rank_idx + 1),
                "day_of_week": dow,
                "day_name": str(row["day_name"]),
                "hour_local": hour_local,
                "hour_utc": int(hour_utc),
                "recommended_format": str(row["format_type"]),
                "predicted_score": round(float(row["predicted_score"]), 2),
                "score_p10": round(float(row["score_p10"]), 2),
                "score_p90": round(float(row["score_p90"]), 2),
                "confidence_score": round(float(row["confidence_score"]), 2),
                "lift_vs_grid_mean_pct": round(float(row["lift_vs_grid_mean_pct"]), 1),
            }
            ranked_windows.append(window_dict)

        return ranked_windows
