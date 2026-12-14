"""AdVisor ML Engine — Cohort Group Normalizer.

Standardizes target metrics (S_reach, S_save, S_loyalty) within
(platform, business_niche, follower_bucket) cohorts to eliminate cross-platform
and account-scale algorithmic disparities.
Reference: docs/04_system_architecture_and_specs.md §0.1 (D3), §2.2 (Stage 5).
"""

from typing import Any, Dict, Optional, Tuple
import numpy as np
import pandas as pd

from ml_engine.constants import FOLLOWER_BUCKETS, TargetMetric


def assign_follower_bucket(follower_count: float) -> str:
    """
    [WHAT IT DOES]: Maps a raw follower count number into one of 4 standardized discrete cohort buckets.
    [CASE STUDY / EXAMPLE]: 12,500 followers -> returns "10k-100k"; 5,000,000 followers -> returns ">1M".
    [DEFENSE POINT]: Partitions power-law account distributions into homogeneous cohorts for fair evaluation.
    [SPEAKER CUE (بالعربي)]: بنقسم الحسابات لـ 4 شرائح حجم عشان نقارن كل حساب بالحسابات اللي في نفس مستواه بس.
    """
    fc = max(0.0, float(follower_count or 0.0))
    if fc < 10000:
        return "<10k"
    elif fc < 100000:
        return "10k-100k"
    elif fc < 1000000:
        return "100k-1M"
    else:
        return ">1M"


class GroupNormalizer:
    """Computes within-cohort standardized scores and exports cohort statistics for inference."""

    TARGET_COLUMNS = (
        TargetMetric.S_REACH.value,
        TargetMetric.S_SAVE.value,
        TargetMetric.S_LOYALTY.value,
    )

    def __init__(self, stats: Optional[Dict[str, Dict[str, float]]] = None) -> None:
        self.stats: Dict[str, Dict[str, float]] = stats or {}

    @classmethod
    def make_cohort_key(cls, platform: str, niche: str, bucket: str, target: str) -> str:
        """
        [WHAT IT DOES]: Constructs a deterministic string key for looking up a cohort's mean and standard deviation.
        [CASE STUDY / EXAMPLE]: ("instagram", "fitness", "10k-100k", "S_save") -> "instagram:fitness:10k-100k:S_save".
        [DEFENSE POINT]: Ensures O(1) hash table lookup speed during online 504-grid candidate scoring.
        [SPEAKER CUE (بالعربي)]: بنعمل مفتاح بحث فريد وسريع لكل شريحة عشان نجيب المتوسط والانحراف المعياري بتاعها في جزء من الثانية.
        """
        return f"{platform}:{niche}:{bucket}:{target}"

    def fit(self, df: pd.DataFrame) -> "GroupNormalizer":
        """
        [WHAT IT DOES]: Computes training-split mean and standard deviation for each (platform, niche, bucket, target) cohort.
        [CASE STUDY / EXAMPLE]: Fits on training posts -> learns that Instagram fitness accounts <10k have mean S_reach=0.20, std=0.10.
        [DEFENSE POINT]: Strictly fits on training split only, eliminating target leakage into validation or test folds.
        [SPEAKER CUE (بالعربي)]: بنحسب المتوسط والانحراف المعياري لكل شريحة من داتا التدريب بس عشان نمنع أي تسريب للمعلومات.
        """
        df_work = df.copy()
        if "follower_bucket" not in df_work.columns:
            df_work["follower_bucket"] = df_work["follower_count"].apply(assign_follower_bucket)

        cohort_cols = ["platform", "business_niche", "follower_bucket"]
        self.stats = {}

        # Global fallbacks per target
        global_stats = {}
        for target in self.TARGET_COLUMNS:
            if target in df_work.columns:
                valid_vals = df_work[target].dropna()
                global_mean = float(valid_vals.mean()) if not valid_vals.empty else 0.0
                global_std = float(valid_vals.std()) if len(valid_vals) > 1 and valid_vals.std() > 0 else 1.0
                global_stats[target] = {"mean": global_mean, "std": global_std}
            else:
                global_stats[target] = {"mean": 0.0, "std": 1.0}

        # Group-level calculations
        for target in self.TARGET_COLUMNS:
            if target not in df_work.columns:
                continue

            grouped = df_work.groupby(cohort_cols)[target].agg(["mean", "std", "count"])
            for (plat, niche, buck), row in grouped.iterrows():
                key = self.make_cohort_key(str(plat), str(niche), str(buck), target)
                mean_val = float(row["mean"]) if not np.isnan(row["mean"]) else global_stats[target]["mean"]
                std_val = float(row["std"]) if not np.isnan(row["std"]) and row["std"] > 1e-6 else global_stats[target]["std"]
                self.stats[key] = {
                    "mean": round(mean_val, 6),
                    "std": round(std_val, 6),
                    "count": int(row["count"]),
                }

        self.stats["_global"] = global_stats
        return self

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        [WHAT IT DOES]: Standardizes target columns into z-scores: z = (y - cohort_mean) / cohort_std.
        [CASE STUDY / EXAMPLE]: S_reach=0.20 in a cohort with mean=0.20, std=0.10 -> transforms to z = 0.0.
        [DEFENSE POINT]: Eliminates cross-platform algorithmic disparity so LightGBM learns relative excellence.
        [SPEAKER CUE (بالعربي)]: بنحول أرقام الأهداف لـ Z-Score عشان الموديل يتعلم إيه البوست المتفوق نسبياً مقارنة بزملائه في نفس المجال.
        """
        df_out = df.copy()
        if "follower_bucket" not in df_out.columns:
            df_out["follower_bucket"] = df_out["follower_count"].apply(assign_follower_bucket)

        global_stats = self.stats.get("_global", {})

        for target in self.TARGET_COLUMNS:
            if target not in df_out.columns:
                continue

            norm_col = f"{target}_normalized"
            normalized_vals = []

            for _, row in df_out.iterrows():
                val = row.get(target, np.nan)
                if val is None or np.isnan(val):
                    normalized_vals.append(np.nan)
                    continue

                plat = str(row.get("platform", "instagram"))
                niche = str(row.get("business_niche", "creators"))
                buck = str(row.get("follower_bucket", "<10k"))

                key = self.make_cohort_key(plat, niche, buck, target)
                cohort_stat = self.stats.get(key)

                if cohort_stat is not None:
                    mean_val = cohort_stat["mean"]
                    std_val = cohort_stat["std"]
                else:
                    target_glob = global_stats.get(target, {"mean": 0.0, "std": 1.0})
                    mean_val = target_glob["mean"]
                    std_val = target_glob["std"]

                std_val = std_val if std_val > 1e-6 else 1.0
                z = (float(val) - mean_val) / std_val
                normalized_vals.append(round(z, 6))

            df_out[norm_col] = normalized_vals

        return df_out

    def inverse_transform_score(
        self,
        normalized_score: float,
        platform: str,
        niche: str,
        follower_bucket: str,
        target: str,
    ) -> float:
        """
        [WHAT IT DOES]: Converts a normalized z-score back to its cohort's raw target scale: y = (z * std) + mean.
        [CASE STUDY / EXAMPLE]: z = 0.0 for cohort with mean=0.20, std=0.10 -> converts back to raw S_reach = 0.20.
        [DEFENSE POINT]: Restores interpretable empirical units for API outputs and client explanations.
        [SPEAKER CUE (بالعربي)]: بنرجع التوقع من Z-Score للأرقام الأصلية المفهومة للعميل عشان يسهل تفسيرها وعرضها.
        """
        key = self.make_cohort_key(platform, niche, follower_bucket, target)
        cohort_stat = self.stats.get(key)
        if cohort_stat is None:
            global_stat = self.stats.get("_global", {}).get(target, {"mean": 0.0, "std": 1.0})
            mean_val = global_stat["mean"]
            std_val = global_stat["std"]
        else:
            mean_val = cohort_stat["mean"]
            std_val = cohort_stat["std"]

        return (normalized_score * std_val) + mean_val

    def to_dict(self) -> Dict[str, Any]:
        """
        [WHAT IT DOES]: Serializes fitted cohort normalization statistics into a dictionary for JSON export.
        [CASE STUDY / EXAMPLE]: Returns dictionary saved as normalizer.json in model release directory.
        [DEFENSE POINT]: Guarantees that inference uses the exact training cohort parameters without re-fitting.
        [SPEAKER CUE (بالعربي)]: بنحفظ بارامترات التطبيع في ملف JSON عشان الإنفرينس يستخدم نفس الأرقام بالظبط بدون أي إعادة حساب.
        """
        return self.stats

    @classmethod
    def from_dict(cls, stats: Dict[str, Any]) -> "GroupNormalizer":
        """
        [WHAT IT DOES]: Deserializes saved cohort normalization statistics from a dictionary into a ready normalizer.
        [CASE STUDY / EXAMPLE]: Input dictionary from normalizer.json -> returns ready GroupNormalizer instance.
        [DEFENSE POINT]: Fast zero-overhead loader for real-time inference in production.
        [SPEAKER CUE (بالعربي)]: بنحمل ملف التطبيع المحفوظ عشان نستخدمه في التنبؤ بدون أي تأخير.
        """
        return cls(stats=stats)
