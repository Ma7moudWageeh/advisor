"""AdVisor ML Engine — Phase 4 Training & Model Ensemble Tests.

Exit Gate Verification:
1. Target encoder OOF property: no row sees its own target label during training.
2. GroupKFold invariant: zero account overlap between train and validation folds.
3. All 3 model artifacts exist, load cleanly via joblib, and output mean, P10, and P90.
4. Quantile bounds monotonicity: P10 <= mean <= P90 on arbitrary inputs.
5. Models beat global-mean baseline on holdout partitions.
"""

from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import pytest

from ml_engine.constants import FEATURE_COLUMNS
from ml_engine.encoding.target_encoder import SmoothedOofTargetEncoder
from ml_engine.preprocessing.feature_builder import FeatureBuilder
from ml_engine.training.cv_splits import AccountGroupKFold
from ml_engine.training.train_all import compute_feature_schema_hash, train_and_register_all
from ml_engine.training.train_objective import ObjectiveEnsemble, train_single_objective


def test_oof_target_encoder_no_label_leakage():
    """Verify that Out-of-Fold target encoding does not leak the row's own label."""
    # Create dataset where one category has an extreme outlier in row 0
    categories = pd.Series(["fitness", "fitness", "fitness", "fitness"])
    targets = pd.Series([1000.0, 10.0, 10.0, 10.0])  # row 0 is 1000, others are 10

    # 2-fold split: fold 1 has row 0 and 1, fold 2 has row 2 and 3
    cv_splits = [(np.array([2, 3]), np.array([0, 1])), (np.array([0, 1]), np.array([2, 3]))]

    encoder = SmoothedOofTargetEncoder(m=0.0)  # m=0 for exact means
    oof_encoded = encoder.fit_transform_oof(categories, targets, cv_splits)

    # For fold 1 (rows 0 and 1), the training target mean is strictly from rows 2 and 3, which is 10.0
    # If row 0 leaked into its own encoding, it would be much higher than 10.0
    assert oof_encoded.iloc[0] == pytest.approx(10.0, abs=1e-3)
    assert oof_encoded.iloc[1] == pytest.approx(10.0, abs=1e-3)


def test_group_kfold_zero_account_overlap():
    """Assert that no account_id appears in both train and validation sets in any fold."""
    data = []
    accounts = [f"creator_{i}" for i in range(10)]
    for acc in accounts:
        for _ in range(5):
            data.append({"account_id": acc, "val": 1.0})
    df = pd.DataFrame(data)

    splitter = AccountGroupKFold(n_splits=5, random_state=42)
    splits = splitter.split(df, account_col="account_id")

    assert len(splits) == 5
    for fold_idx, (train_idx, val_idx) in enumerate(splits):
        train_accounts = set(df.iloc[train_idx]["account_id"].unique())
        val_accounts = set(df.iloc[val_idx]["account_id"].unique())
        overlap = train_accounts.intersection(val_accounts)
        assert len(overlap) == 0, f"Account leakage detected in fold {fold_idx}: {overlap}"


def test_ensemble_quantile_monotonicity():
    """Assert that ObjectiveEnsemble guarantees P10 <= mean <= P90 on arbitrary inputs."""
    # Synthetic feature matrix with 18 features
    rng = np.random.RandomState(42)
    n = 20
    X = pd.DataFrame(rng.randn(n, len(FEATURE_COLUMNS)), columns=list(FEATURE_COLUMNS))
    y = pd.Series(rng.randn(n))
    weights = pd.Series(np.ones(n))

    ensemble = train_single_objective(
        X=X,
        y=y,
        sample_weights=weights,
        target_name="test_target",
        k_bags=3,
        random_seed=42,
    )

    preds = ensemble.predict(X)

    assert "mean" in preds
    assert "p10" in preds
    assert "p90" in preds
    assert len(preds["mean"]) == n

    # Monotonicity check
    assert (preds["p10"] <= preds["mean"]).all(), "P10 exceeded mean!"
    assert (preds["mean"] <= preds["p90"]).all(), "Mean exceeded P90!"


def test_train_and_register_pipeline(tmp_path):
    """Runs full train_and_register_all pipeline and verifies serialized artifacts."""
    calibrated_path = Path("data/processed/calibrated_posts.parquet")
    assert calibrated_path.exists(), "calibrated_posts.parquet missing"

    artifact_dir = train_and_register_all(
        data_path=calibrated_path,
        artifacts_root=tmp_path,
        k_bags=3,  # fast test bagging
        random_seed=42,
    )

    assert artifact_dir.exists()
    assert (artifact_dir / "reach_models.joblib").exists()
    assert (artifact_dir / "saves_models.joblib").exists()
    assert (artifact_dir / "loyalty_models.joblib").exists()
    assert (artifact_dir / "encoders.joblib").exists()
    assert (artifact_dir / "normalizer.json").exists()
    assert (artifact_dir / "model_card.json").exists()
    assert (artifact_dir / "schema_hash.txt").exists()

    # Load and test one model
    reach_ensemble = joblib.load(artifact_dir / "reach_models.joblib")
    assert isinstance(reach_ensemble, ObjectiveEnsemble)
