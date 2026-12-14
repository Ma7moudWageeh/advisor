"""AdVisor ML Engine — Phase 3 Calibration & Target Imputation Tests.

Exit Gate Verification:
1. Hurdle model produces valid non-negative predictions and handles zero-rate fallback.
2. Ridge reach model estimates reach with Duan smearing correction.
3. Nested CV on Tier A beats naive mean and median baselines with bootstrap 95% CIs.
4. All calibrated rows (Tier C) strictly have saves_source="calibrated" and sample_weight=0.5 (P5).
5. All observed rows (Tier A/B) retain saves_source="observed" and sample_weight=1.0.
6. calibrated_posts.parquet has zero null targets across S_reach, S_save, S_loyalty.
"""

from pathlib import Path
import numpy as np
import pandas as pd
import pytest

from ml_engine.calibration.apply_calibration import CalibrationPipeline
from ml_engine.calibration.calibration_eval import CalibrationEvaluator
from ml_engine.calibration.common_features import extract_calibration_features
from ml_engine.calibration.hurdle_saves import HurdleSavesModel
from ml_engine.calibration.ols_reach import RidgeReachModel
from ml_engine.constants import (
    METRIC_SOURCE_CALIBRATED,
    METRIC_SOURCE_OBSERVED,
    SOURCE_TIER_A,
    SOURCE_TIER_B,
    SOURCE_TIER_C,
    WEIGHT_CALIBRATED,
    WEIGHT_OBSERVED,
)


@pytest.fixture
def sample_calibration_data():
    """Generates synthetic test vectors to test Hurdle model with zeros."""
    rng = np.random.RandomState(42)
    n = 60
    likes = rng.uniform(50, 500, size=n)
    comments = rng.uniform(5, 50, size=n)

    # Induce 15% zeros to test 2-part hurdle
    saves = np.where(rng.rand(n) < 0.15, 0.0, likes * 0.4 + comments * 1.5 + rng.normal(0, 5, n))
    saves = np.maximum(0.0, saves)

    reach = likes * 15.0 + comments * 30.0 + rng.normal(0, 100, n)
    reach = np.maximum(0.0, reach)

    df = pd.DataFrame({
        "likes": likes,
        "comments": comments,
        "hashtag_count": rng.randint(1, 10, size=n),
        "total_caption_words": rng.randint(10, 80, size=n),
        "format_type": ["static"] * 20 + ["reel"] * 20 + ["carousel"] * 20,
        "sin_hour": 0.5,
        "cos_hour": 0.866,
        "follower_count": 10000,
        "saves": saves,
        "reach": reach,
    })
    return df


def test_hurdle_saves_two_part_fit(sample_calibration_data):
    """Verify hurdle model with positive zero-rate fits 2 parts and predicts non-negative."""
    df = sample_calibration_data
    X = extract_calibration_features(df)
    y = df["saves"]

    model = HurdleSavesModel(zero_rate_threshold=0.02, random_state=42)
    model.fit(X, y)

    assert not model.is_fallback_ols_only
    assert model.classifier is not None
    assert model.regressor is not None
    assert model.smearing_factor > 0.0

    preds = model.predict(X)
    assert len(preds) == len(df)
    assert (preds >= 0.0).all()


def test_hurdle_saves_fallback_ols():
    """Verify hurdle model falls back to OLS when zero-rate < 2% (e.g. Tier A)."""
    n = 40
    df = pd.DataFrame({
        "likes": np.linspace(100, 300, n),
        "comments": np.linspace(10, 50, n),
        "hashtag_count": [3] * n,
        "total_caption_words": [40] * n,
        "format_type": ["static"] * n,
        "sin_hour": [0.0] * n,
        "cos_hour": [1.0] * n,
        "follower_count": [10000] * n,
        "saves": np.linspace(20, 150, n),  # All > 0
    })
    X = extract_calibration_features(df)
    y = df["saves"]

    model = HurdleSavesModel(zero_rate_threshold=0.02, random_state=42)
    model.fit(X, y)

    assert model.is_fallback_ols_only
    assert model.classifier is None
    assert model.regressor is not None
    assert model.calibration_sigma > 0.0

    preds = model.predict(X)
    assert (preds >= 0.0).all()


def test_ridge_reach_model():
    """Verify Ridge reach model predicts non-negative reach values with Duan smearing."""
    n = 30
    df = pd.DataFrame({
        "likes": np.linspace(50, 400, n),
        "comments": np.linspace(5, 40, n),
        "hashtag_count": [2] * n,
        "total_caption_words": [30] * n,
        "format_type": ["reel"] * n,
        "sin_hour": [0.707] * n,
        "cos_hour": [0.707] * n,
        "follower_count": [15000] * n,
        "reach": np.linspace(1000, 12000, n),
    })
    X = extract_calibration_features(df)
    y = df["reach"]

    model = RidgeReachModel(random_state=42)
    model.fit(X, y)

    assert model.smearing_factor > 0.0
    preds = model.predict(X)
    assert len(preds) == n
    assert (preds >= 0.0).all()


def test_tier_a_calibration_evaluator():
    """Assert calibration models beat naive baselines on Tier A with bootstrap CIs."""
    data_path = Path(__file__).resolve().parent.parent.parent / "data" / "processed" / "features_preprocessed.parquet"
    assert data_path.exists(), "features_preprocessed.parquet missing"
    df = pd.read_parquet(data_path)
    df_anchor = df[df["data_source"] == SOURCE_TIER_A].copy()

    evaluator = CalibrationEvaluator(n_splits=5, n_bootstraps=50, random_state=42)
    results = evaluator.run_full_evaluation(df_anchor)

    assert results["overall_passed"], "Calibration models failed to beat naive baselines on Tier A."
    assert results["saves_calibration"]["beats_naive_baselines"]
    assert results["reach_calibration"]["beats_naive_baselines"]
    assert results["saves_calibration"]["model_mae"] < results["saves_calibration"]["baseline_mean_mae"]
    assert results["reach_calibration"]["model_mae"] < results["reach_calibration"]["baseline_mean_mae"]


def test_apply_calibration_pipeline(tmp_path):
    """Verify calibration pipeline imputes Tier C and maintains sample weights and provenance (P5)."""
    input_path = Path(__file__).resolve().parent.parent.parent / "data" / "processed" / "features_preprocessed.parquet"
    assert input_path.exists()

    pipeline = CalibrationPipeline(data_path=input_path)
    calibrated_df, meta = pipeline.run(output_dir=tmp_path)

    # 1. Output file exists
    assert (tmp_path / "calibrated_posts.parquet").exists()
    assert (tmp_path / "calibration_manifest.json").exists()

    # 2. No null targets
    assert not calibrated_df["saves"].isna().any()
    assert not calibrated_df["reach"].isna().any()
    assert not calibrated_df["S_reach"].isna().any()
    assert not calibrated_df["S_save"].isna().any()
    assert not calibrated_df["S_loyalty"].isna().any()
    assert not calibrated_df["S_reach_normalized"].isna().any()
    assert not calibrated_df["S_save_normalized"].isna().any()
    assert not calibrated_df["S_loyalty_normalized"].isna().any()

    # 3. Provenance and weights contract (P5)
    tier_c = calibrated_df[calibrated_df["data_source"] == SOURCE_TIER_C]
    assert (tier_c["saves_source"] == METRIC_SOURCE_CALIBRATED).all()
    assert (tier_c["reach_source"] == METRIC_SOURCE_CALIBRATED).all()
    assert (tier_c["sample_weight"] == WEIGHT_CALIBRATED).all()
    assert (tier_c["sample_weight"] == 0.5).all()

    tier_a = calibrated_df[calibrated_df["data_source"] == SOURCE_TIER_A]
    assert (tier_a["saves_source"] == METRIC_SOURCE_OBSERVED).all()
    assert (tier_a["reach_source"] == METRIC_SOURCE_OBSERVED).all()
    assert (tier_a["sample_weight"] == WEIGHT_OBSERVED).all()
    assert (tier_a["sample_weight"] == 1.0).all()

    tier_b = calibrated_df[calibrated_df["data_source"] == SOURCE_TIER_B]
    assert (tier_b["saves_source"] == METRIC_SOURCE_OBSERVED).all()
    assert (tier_b["reach_source"] == METRIC_SOURCE_OBSERVED).all()
    assert (tier_b["sample_weight"] == WEIGHT_OBSERVED).all()
    assert (tier_b["sample_weight"] == 1.0).all()
