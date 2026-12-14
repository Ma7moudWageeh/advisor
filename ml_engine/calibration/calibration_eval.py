"""AdVisor ML Engine — Calibration Evaluation Suite.

Evaluates saves and reach calibration models on Tier A anchor data
using K-fold cross-validation, baseline comparisons, and bootstrap 95% CIs.
Reference: docs/04_system_architecture_and_specs.md §2.2 (Stage 3), §5 (Phase 3 exit gate).
"""

from typing import Any, Dict, List
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import KFold

from ml_engine.calibration.common_features import extract_calibration_features
from ml_engine.calibration.hurdle_saves import HurdleSavesModel
from ml_engine.calibration.ols_reach import RidgeReachModel


class CalibrationEvaluator:
    """Evaluates calibration models and benchmarks against naive baselines."""

    def __init__(self, n_splits: int = 5, n_bootstraps: int = 100, random_state: int = 42) -> None:
        self.n_splits = n_splits
        self.n_bootstraps = n_bootstraps
        self.random_state = random_state

    def evaluate_target(
        self,
        df_anchor: pd.DataFrame,
        target_col: str,
        model_type: str = "saves",
    ) -> Dict[str, Any]:
        """Runs K-fold CV and calculates metrics and bootstrap CIs."""
        X = extract_calibration_features(df_anchor)
        y = np.asarray(df_anchor[target_col].dropna(), dtype=float)
        X = X.loc[df_anchor[target_col].notna()]

        kf = KFold(n_splits=self.n_splits, shuffle=True, random_state=self.random_state)
        oof_preds = np.zeros(len(y))

        for train_idx, val_idx in kf.split(X, y):
            X_tr, y_tr = X.iloc[train_idx], y[train_idx]
            X_val = X.iloc[val_idx]

            if model_type == "saves":
                model = HurdleSavesModel(random_state=self.random_state).fit(X_tr, y_tr)
            else:
                model = RidgeReachModel(random_state=self.random_state).fit(X_tr, y_tr)

            oof_preds[val_idx] = model.predict(X_val)

        # Calculate model metrics
        model_mae = float(mean_absolute_error(y, oof_preds))
        model_r2 = float(r2_score(y, oof_preds))

        # Benchmark against naive baselines
        mean_baseline_preds = np.full_like(y, fill_value=np.mean(y))
        median_baseline_preds = np.full_like(y, fill_value=np.median(y))

        baseline_mean_mae = float(mean_absolute_error(y, mean_baseline_preds))
        baseline_median_mae = float(mean_absolute_error(y, median_baseline_preds))

        # Bootstrap 95% Confidence Interval on Model MAE
        rng = np.random.RandomState(self.random_state)
        boot_maes: List[float] = []
        for _ in range(self.n_bootstraps):
            sample_idx = rng.choice(len(y), size=len(y), replace=True)
            boot_mae = mean_absolute_error(y[sample_idx], oof_preds[sample_idx])
            boot_maes.append(float(boot_mae))

        ci_low = float(np.percentile(boot_maes, 2.5))
        ci_high = float(np.percentile(boot_maes, 97.5))

        beats_baselines = model_mae < min(baseline_mean_mae, baseline_median_mae)

        return {
            "target": target_col,
            "model_type": model_type,
            "n_samples": len(y),
            "model_mae": round(model_mae, 2),
            "model_r2": round(model_r2, 4),
            "baseline_mean_mae": round(baseline_mean_mae, 2),
            "baseline_median_mae": round(baseline_median_mae, 2),
            "mae_ci_95": [round(ci_low, 2), round(ci_high, 2)],
            "beats_naive_baselines": beats_baselines,
        }

    def run_full_evaluation(self, df_anchor: pd.DataFrame) -> Dict[str, Any]:
        """Runs evaluation across both saves and reach calibration models."""
        saves_res = self.evaluate_target(df_anchor, target_col="saves", model_type="saves")
        reach_res = self.evaluate_target(df_anchor, target_col="reach", model_type="reach")

        return {
            "saves_calibration": saves_res,
            "reach_calibration": reach_res,
            "overall_passed": saves_res["beats_naive_baselines"] and reach_res["beats_naive_baselines"],
        }
