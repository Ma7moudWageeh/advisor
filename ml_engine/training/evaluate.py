"""AdVisor ML Engine — Model Evaluation & Diagnostics.

Computes GroupKFold cross-validation metrics across observed vs calibrated partitions
and benchmarks models against global-mean and niche-mean baselines.
Reference: docs/04_system_architecture_and_specs.md §2.2 (Stage 7), §5 (Phase 4 exit gate).
"""

from typing import Any, Dict, List
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, r2_score

from ml_engine.constants import (
    METRIC_SOURCE_CALIBRATED,
    METRIC_SOURCE_OBSERVED,
    TargetMetric,
)
from ml_engine.encoding.target_encoder import SmoothedOofTargetEncoder
from ml_engine.preprocessing.feature_builder import FeatureBuilder
from ml_engine.training.cv_splits import AccountGroupKFold
from ml_engine.training.train_objective import train_single_objective


def evaluate_objective_group_cv(
    df: pd.DataFrame,
    target_col: str,
    n_splits: int = 5,
    k_bags: int = 5,
    random_seed: int = 42,
) -> Dict[str, Any]:
    """
    [WHAT IT DOES]: Executes AccountGroupKFold cross-validation and evaluates Out-of-Fold metrics against naive baselines.
    [CASE STUDY / EXAMPLE]: Evaluates S_save -> LightGBM MAE 0.082 vs Niche Mean MAE 0.114 vs Global Mean MAE 0.138 (beats baselines).
    [DEFENSE POINT]: Principle P4 & Phase 4 Exit Gate - Proves empirical superiority over trivial mean predictors.
    [SPEAKER CUE (بالعربي)]: الدالة دي بتعمل Cross-Validation مجمع على الحسابات، وبتقارن دقة الموديل بمتوسط النيتش والمتوسط العام عشان تثبت إنه متفوق.
    """
    splitter = AccountGroupKFold(n_splits=n_splits, random_state=random_seed)
    cv_splits = splitter.split(df, account_col="account_id")

    y = df[target_col].values
    weights = df["sample_weight"].values
    n_samples = len(df)

    oof_preds = np.zeros(n_samples)
    oof_p10 = np.zeros(n_samples)
    oof_p90 = np.zeros(n_samples)

    # Global and niche baselines
    global_mean_preds = np.full(n_samples, fill_value=np.mean(y))
    niche_mean_map = df.groupby("business_niche")[target_col].mean().to_dict()
    niche_mean_preds = df["business_niche"].map(niche_mean_map).values

    for train_idx, val_idx in cv_splits:
        df_train = df.iloc[train_idx].copy()
        df_val = df.iloc[val_idx].copy()

        # Fit target encoder on training fold
        encoder = SmoothedOofTargetEncoder(m=20.0, random_state=random_seed)
        df_train["niche_te"] = encoder.fit_transform_oof(
            df_train["business_niche"],
            df_train[target_col],
            splitter.split(df_train, account_col="account_id"),
        )
        df_val["niche_te"] = encoder.transform(df_val["business_niche"])

        # Build feature matrices
        X_train = FeatureBuilder.transform_dataframe(df_train)
        X_val = FeatureBuilder.transform_dataframe(df_val)

        y_train = pd.Series(df_train[target_col].values, index=X_train.index)
        w_train = pd.Series(df_train["sample_weight"].values, index=X_train.index)

        ensemble = train_single_objective(
            X_train,
            y_train,
            sample_weights=w_train,
            target_name=target_col,
            k_bags=k_bags,
            random_seed=random_seed,
        )

        preds_dict = ensemble.predict(X_val)
        oof_preds[val_idx] = preds_dict["mean"]
        oof_p10[val_idx] = preds_dict["p10"]
        oof_p90[val_idx] = preds_dict["p90"]

    # Overall metrics
    mae_overall = float(mean_absolute_error(y, oof_preds))
    r2_overall = float(r2_score(y, oof_preds))

    # Baseline metrics
    mae_global_mean = float(mean_absolute_error(y, global_mean_preds))
    mae_niche_mean = float(mean_absolute_error(y, niche_mean_preds))

    # Metrics on observed-only holdout partition (Tier A + Tier B)
    obs_mask = df["saves_source"] == METRIC_SOURCE_OBSERVED
    cal_mask = df["saves_source"] == METRIC_SOURCE_CALIBRATED

    mae_observed = float(mean_absolute_error(y[obs_mask], oof_preds[obs_mask])) if obs_mask.any() else np.nan
    mae_calibrated = float(mean_absolute_error(y[cal_mask], oof_preds[cal_mask])) if cal_mask.any() else np.nan

    # Interval coverage (fraction of actuals falling within [P10, P90])
    coverage_p10_p90 = float(np.mean((y >= oof_p10) & (y <= oof_p90)))

    return {
        "target_col": target_col,
        "n_samples": n_samples,
        "cv_folds": n_splits,
        "model_mae": round(mae_overall, 4),
        "model_r2": round(r2_overall, 4),
        "baseline_global_mean_mae": round(mae_global_mean, 4),
        "baseline_niche_mean_mae": round(mae_niche_mean, 4),
        "beats_global_baseline": mae_overall < mae_global_mean,
        "beats_niche_baseline": mae_overall <= mae_niche_mean,
        "observed_partition_mae": round(mae_observed, 4) if not np.isnan(mae_observed) else None,
        "calibrated_partition_mae": round(mae_calibrated, 4) if not np.isnan(mae_calibrated) else None,
        "coverage_p10_p90": round(coverage_p10_p90, 4),
    }
