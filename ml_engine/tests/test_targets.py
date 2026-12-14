"""AdVisor ML Engine — Phase 2 Target Formulas & Group Normalizer Tests.

Exit Gate Verification:
1. Exact mathematical equality of S_reach, S_save, S_loyalty against hand-computed vectors.
2. Group normalizer standardizes within cohorts and exports inversion statistics.
"""

import math
import numpy as np
import pandas as pd
import pytest

from ml_engine.constants import TargetMetric
from ml_engine.preprocessing.group_normalizer import (
    GroupNormalizer,
    assign_follower_bucket,
)
from ml_engine.preprocessing.target_builder import TargetBuilder


def test_s_reach_hand_computed_vector():
    """Verify S_reach = ln(1 + reach / (followers + 1.0))."""
    # Vector 1: reach = 1000, followers = 9999 -> ratio = 1000 / 10000 = 0.1
    # ln(1 + 0.1) = ln(1.1) ≈ 0.095310
    score_1 = TargetBuilder.compute_s_reach(reach=1000.0, follower_count=9999.0)
    expected_1 = math.log1p(0.1)
    assert score_1 == pytest.approx(expected_1, abs=1e-5)

    # Vector 2: reach = 0, followers = 5000 -> ln(1 + 0) = 0.0
    score_2 = TargetBuilder.compute_s_reach(reach=0.0, follower_count=5000.0)
    assert score_2 == 0.0

    # Vector 3: reach is NaN, views = 3000, followers = 2999 -> ratio = 3000 / 3000 = 1.0
    # ln(1 + 1.0) = ln(2.0) ≈ 0.693147
    score_3 = TargetBuilder.compute_s_reach(reach=np.nan, follower_count=2999.0, views=3000.0)
    expected_3 = math.log(2.0)
    assert score_3 == pytest.approx(expected_3, abs=1e-5)


def test_s_save_hand_computed_vector():
    """Verify S_save = saves / (likes + saves + 10.0)."""
    # Vector 1: saves = 50, likes = 140 -> 50 / (140 + 50 + 10) = 50 / 200 = 0.25
    score_1 = TargetBuilder.compute_s_save(saves=50.0, likes=140.0)
    assert score_1 == pytest.approx(0.25, abs=1e-6)

    # Vector 2: saves = 0, likes = 90 -> 0 / 100 = 0.0
    score_2 = TargetBuilder.compute_s_save(saves=0.0, likes=90.0)
    assert score_2 == 0.0

    # Vector 3: saves is NaN -> returns NaN
    score_3 = TargetBuilder.compute_s_save(saves=np.nan, likes=100.0)
    assert np.isnan(score_3)


def test_s_loyalty_hand_computed_vector():
    """Verify S_loyalty = (3.0 * shares + 2.0 * comments) / (likes + 10.0)."""
    # Vector 1: shares = 10, comments = 20, likes = 60
    # (3*10 + 2*20) / (60 + 10) = 70 / 70 = 1.0
    score_1 = TargetBuilder.compute_s_loyalty(shares=10.0, comments=20.0, likes=60.0)
    assert score_1 == pytest.approx(1.0, abs=1e-6)

    # Vector 2 (zero likes edge case): shares = 5, comments = 5, likes = 0
    # (15 + 10) / (0 + 10) = 25 / 10 = 2.5
    score_2 = TargetBuilder.compute_s_loyalty(shares=5.0, comments=5.0, likes=0.0)
    assert score_2 == pytest.approx(2.5, abs=1e-6)


def test_follower_bucket_assignment():
    """Verify follower counts partition into the 4 canonical buckets."""
    assert assign_follower_bucket(500) == "<10k"
    assert assign_follower_bucket(9999) == "<10k"
    assert assign_follower_bucket(10000) == "10k-100k"
    assert assign_follower_bucket(55000) == "10k-100k"
    assert assign_follower_bucket(100000) == "100k-1M"
    assert assign_follower_bucket(999999) == "100k-1M"
    assert assign_follower_bucket(1000000) == ">1M"
    assert assign_follower_bucket(5000000) == ">1M"


def test_group_normalizer_standardization():
    """Verify within-cohort z-score calculation and inverse transform."""
    data = [
        {"platform": "instagram", "business_niche": "fitness", "follower_count": 5000, "S_reach": 0.10, "S_save": 0.20, "S_loyalty": 0.50},
        {"platform": "instagram", "business_niche": "fitness", "follower_count": 8000, "S_reach": 0.30, "S_save": 0.40, "S_loyalty": 0.90},
        {"platform": "instagram", "business_niche": "fitness", "follower_count": 6000, "S_reach": 0.20, "S_save": 0.30, "S_loyalty": 0.70},
    ]
    df = pd.DataFrame(data)

    normalizer = GroupNormalizer()
    normalizer.fit(df)
    transformed_df = normalizer.transform(df)

    # Mean of S_reach in this cohort is 0.20, std is 0.10
    # For S_reach=0.20, normalized score should be 0.0
    z_mid = transformed_df.loc[2, "S_reach_normalized"]
    assert z_mid == pytest.approx(0.0, abs=1e-4)

    # Inversion test: 0.0 should convert back to 0.20
    recovered = normalizer.inverse_transform_score(
        normalized_score=0.0,
        platform="instagram",
        niche="fitness",
        follower_bucket="<10k",
        target="S_reach",
    )
    assert recovered == pytest.approx(0.20, abs=1e-4)
