"""AdVisor ML Engine — Ridge Reach Calibration Model.

Estimates unobserved reach for Tier C Instagram posts using Ridge-regularized OLS
on log-scale engagement with Duan smearing correction.
Reference: docs/04_system_architecture_and_specs.md §2.2 (Stage 3).
"""

from typing import Optional
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge


class RidgeReachModel:
    """Ridge-regularized OLS model for reach/impressions calibration."""

    def __init__(self, alpha: float = 1.0, random_state: int = 42) -> None:
        self.alpha = alpha
        self.random_state = random_state
        self.model = Ridge(alpha=self.alpha, random_state=self.random_state)
        self.smearing_factor: float = 1.0
        self.calibration_sigma: float = 0.0

    def fit(self, X: pd.DataFrame, y: pd.Series) -> "RidgeReachModel":
        """Fits Ridge model on observed reach/impressions."""
        y_arr = np.asarray(y, dtype=float)
        valid_mask = ~np.isnan(y_arr)
        X_clean = X.loc[valid_mask]
        y_clean = y_arr[valid_mask]

        if len(y_clean) == 0:
            raise ValueError("No valid observed rows provided to fit RidgeReachModel.")

        log_y = np.log1p(np.maximum(0.0, y_clean))
        self.model.fit(X_clean, log_y)

        preds_log = self.model.predict(X_clean)
        residuals = log_y - preds_log
        self.calibration_sigma = float(np.std(residuals))
        self.smearing_factor = float(np.mean(np.exp(residuals)))

        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        """Predicts expected reach (non-negative)."""
        preds_log = self.model.predict(X)
        expected_reach = np.maximum(0.0, np.exp(preds_log) * self.smearing_factor - 1.0)
        return np.round(expected_reach, 2)
