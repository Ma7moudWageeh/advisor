"""AdVisor ML Engine — Deterministic Target Builder.

Implements the three verbatim target formulations from blueprint §5 and spec §2.3:
1. Reach & Discovery: S_reach = ln(1 + reach / (follower_count + 1.0))
2. Engagement & Saves: S_save = saves / (likes + saves + 10.0)
3. Audience Loyalty:   S_loyalty = (3.0 * shares + 2.0 * comments) / (likes + 10.0)
"""

from typing import Dict, Optional
import math
import numpy as np
import pandas as pd

from ml_engine.constants import TargetMetric


class TargetBuilder:
    """Computes continuous performance targets with documented mathematical epsilons."""

    EPSILON_DENOMINATOR: float = 10.0  # Bayesian prior smoothing constant to prevent division by zero

    @classmethod
    def compute_s_reach(
        cls,
        reach: Optional[float],
        follower_count: float,
        views: Optional[float] = None,
    ) -> float:
        """
        [WHAT IT DOES]: Calculates normalized audience discovery reach score using logarithmic compression.
        [CASE STUDY / EXAMPLE]: reach=1000, followers=9999 -> ratio=0.1 -> ln(1 + 0.1) = ln(1.1) ≈ 0.09531.
        [DEFENSE POINT]: math.log1p compresses heavy-tailed viral outliers so extreme reach spikes do not distort training.
        [SPEAKER CUE (بالعربي)]: بنحسب نسبة الوصول بالنسبة لعدد المتابعين ونمررها على log1p عشان نضغط الفيديوهات الفيروسية الشاذة.
        """
        val = reach
        if val is None or (isinstance(val, (float, np.floating)) and np.isnan(val)):
            val = views  # Fallback to video play count when reach is absent (e.g. TikTok)

        if val is None or (isinstance(val, (float, np.floating)) and np.isnan(val)):
            return float(np.nan)

        eff_reach = max(0.0, float(val))
        eff_followers = max(0.0, float(follower_count))

        # + 1.0 epsilon in denominator prevents division by zero when account has 0 followers
        ratio = eff_reach / (eff_followers + 1.0)
        # log1p(x) computes ln(1 + x) with numerical precision for small values
        return float(math.log1p(ratio))

    @classmethod
    def compute_s_save(
        cls,
        saves: Optional[float],
        likes: float,
    ) -> float:
        """
        [WHAT IT DOES]: Calculates bookmark intent score as ratio of saves over total engagement plus epsilon.
        [CASE STUDY / EXAMPLE]: saves=50, likes=140 -> 50 / (140 + 50 + 10.0) = 50 / 200 = 0.25.
        [DEFENSE POINT]: +10.0 epsilon stabilizes low-engagement posts (e.g. 1 save on 1 like won't falsely show 50% saves).
        [SPEAKER CUE (بالعربي)]: دي معادلة الاهتمام والحفظ؛ حطينا 10 في المقام عشان بوست جاب لايك واحد وسيف واحد ميبقاش واخد 50% كذباً.
        """
        if saves is None or (isinstance(saves, (float, np.floating)) and np.isnan(saves)):
            return float(np.nan)

        eff_saves = max(0.0, float(saves))
        eff_likes = max(0.0, float(likes))

        # Denominator adds 10.0 to dampen small sample noise and prevent zero-division
        denom = eff_likes + eff_saves + cls.EPSILON_DENOMINATOR
        return float(eff_saves / denom)

    @classmethod
    def compute_s_loyalty(
        cls,
        shares: float,
        comments: float,
        likes: float,
    ) -> float:
        """
        [WHAT IT DOES]: Calculates deep audience community loyalty weighting shares (3x) and comments (2x) over likes.
        [CASE STUDY / EXAMPLE]: shares=10, comments=20, likes=60 -> (30 + 40) / (60 + 10) = 70 / 70 = 1.0.
        [DEFENSE POINT]: Shares and comments represent much higher effort than passive double-tap likes.
        [SPEAKER CUE (بالعربي)]: الشير وزنه 3 والكومنت وزنه 2 لأنهم مجهود حقيقي من الجمهور مقارنة باللايك البسيط.
        """
        eff_shares = max(0.0, float(shares or 0.0))
        eff_comments = max(0.0, float(comments or 0.0))
        eff_likes = max(0.0, float(likes or 0.0))

        # 3.0x weight for virality shares + 2.0x weight for discussion comments
        numerator = (3.0 * eff_shares) + (2.0 * eff_comments)
        denominator = eff_likes + cls.EPSILON_DENOMINATOR
        return float(numerator / denominator)

    @classmethod
    def compute_targets_for_row(cls, row: pd.Series) -> Dict[str, float]:
        """
        [WHAT IT DOES]: Computes S_reach, S_save, and S_loyalty for a single post record.
        [CASE STUDY / EXAMPLE]: Input Series of post metrics -> returns {"S_reach": 0.095, "S_save": 0.25, "S_loyalty": 1.0}.
        [DEFENSE POINT]: Ensures deterministic multi-target generation with consistent rounding to 6 decimals.
        [SPEAKER CUE (بالعربي)]: بتحسب الأهداف التلاتة لبوست واحد بدقة 6 أرقام عشرية.
        """
        followers = float(row.get("follower_count", 10000) or 10000)
        reach = row.get("reach", None)
        views = row.get("views", None)
        saves = row.get("saves", None)
        likes = float(row.get("likes", 0) or 0.0)
        comments = float(row.get("comments", 0) or 0.0)
        shares = float(row.get("shares", 0) or 0.0)

        s_reach = cls.compute_s_reach(reach, followers, views)
        s_save = cls.compute_s_save(saves, likes)
        s_loyalty = cls.compute_s_loyalty(shares, comments, likes)

        return {
            TargetMetric.S_REACH.value: round(s_reach, 6) if not np.isnan(s_reach) else np.nan,
            TargetMetric.S_SAVE.value: round(s_save, 6) if not np.isnan(s_save) else np.nan,
            TargetMetric.S_LOYALTY.value: round(s_loyalty, 6),
        }

    @classmethod
    def process_dataframe(cls, df: pd.DataFrame) -> pd.DataFrame:
        """
        [WHAT IT DOES]: Batch computes and concatenates target columns to a full DataFrame.
        [CASE STUDY / EXAMPLE]: 1000-row DataFrame -> returns DataFrame with S_reach, S_save, S_loyalty columns appended.
        [DEFENSE POINT]: Vectorized row transformation maintaining exact index parity with input.
        [SPEAKER CUE: بتضيف أعمدة الأهداف المستمرة على الجدول كله دفعة واحدة بنفس ترتيب الصفوف.
        """
        target_records = [cls.compute_targets_for_row(row) for _, row in df.iterrows()]
        targets_df = pd.DataFrame(target_records, index=df.index)
        return pd.concat([df, targets_df], axis=1)
