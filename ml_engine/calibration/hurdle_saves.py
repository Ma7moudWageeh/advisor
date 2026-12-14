"""AdVisor ML Engine — Two-Part Hurdle Saves Calibration Model.

Implements two-part Hurdle model for estimating unobserved Instagram saves:
  Part 1: Logistic regression for P(saves > 0 | x)
  Part 2: Ridge OLS for log1p(saves | saves > 0) with Duan smearing
  Fallback: If zero-rate < 2%, falls back to log-linear Ridge OLS directly.
Reference: docs/04_system_architecture_and_specs.md §2.2 (Stage 3).
"""

from typing import Dict, Optional, Tuple
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression, Ridge


class HurdleSavesModel:
    """Two-part hurdle model with Duan smearing for retransformation bias correction."""

    def __init__(
        self,
        alpha_ridge: float = 1.0,
        zero_rate_threshold: float = 0.02,
        random_state: int = 42,
    ) -> None:
        self.alpha_ridge = alpha_ridge
        self.zero_rate_threshold = zero_rate_threshold
        self.random_state = random_state

        self.classifier: Optional[LogisticRegression] = None
        self.regressor: Optional[Ridge] = None
        self.smearing_factor: float = 1.0
        self.calibration_sigma: float = 0.0
        self.is_fallback_ols_only: bool = False
        self.zero_rate_: float = 0.0

    def fit(self, X: pd.DataFrame, y: pd.Series) -> "HurdleSavesModel":
        """Fits hurdle model on observed saves."""
        y_arr = np.asarray(y, dtype=float)
        valid_mask = ~np.isnan(y_arr)
        X_clean = X.loc[valid_mask]
        y_clean = y_arr[valid_mask]

        n_samples = len(y_clean)
        if n_samples == 0:
            raise ValueError("No valid observed rows provided to fit HurdleSavesModel.")

        zero_count = np.sum(y_clean <= 0)
        self.zero_rate_ = float(zero_count / n_samples)

        if self.zero_rate_ < self.zero_rate_threshold:
            # Fallback to OLS-only on log1p(y)
            self.is_fallback_ols_only = True
            self.classifier = None

            log_y = np.log1p(np.maximum(0.0, y_clean))
            self.regressor = Ridge(alpha=self.alpha_ridge, random_state=self.random_state)
            self.regressor.fit(X_clean, log_y)

            # Compute residuals & Duan smearing factor
            preds_log = self.regressor.predict(X_clean)
            residuals = log_y - preds_log
            self.calibration_sigma = float(np.std(residuals))
            self.smearing_factor = float(np.mean(np.exp(residuals)))
        else:
            self.is_fallback_ols_only = False
            # Part 1: Logistic Regression for P(saves > 0)
            binary_y = (y_clean > 0).astype(int)
            self.classifier = LogisticRegression(random_state=self.random_state, max_iter=500)
            self.classifier.fit(X_clean, binary_y)

            # Part 2: Ridge OLS on positive subset
            pos_mask = y_clean > 0
            X_pos = X_clean.loc[pos_mask]
            y_pos = y_clean[pos_mask]

            log_y_pos = np.log1p(y_pos)
            self.regressor = Ridge(alpha=self.alpha_ridge, random_state=self.random_state)
            self.regressor.fit(X_pos, log_y_pos)

            preds_log_pos = self.regressor.predict(X_pos)
            residuals = log_y_pos - preds_log_pos
            self.calibration_sigma = float(np.std(residuals))
            self.smearing_factor = float(np.mean(np.exp(residuals)))

        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        """Predicts expected saves values (non-negative)."""
        if self.regressor is None:
            raise RuntimeError("Model has not been fitted yet.")

        preds_log = self.regressor.predict(X)
        # Apply Duan smearing retransformation: E[y|pos] = exp(pred_log) * smearing - 1
        pos_expected = np.maximum(0.0, np.exp(preds_log) * self.smearing_factor - 1.0)

        if self.is_fallback_ols_only or self.classifier is None:
            return np.round(pos_expected, 2)

        p_pos = self.classifier.predict_proba(X)[:, 1]
        final_preds = p_pos * pos_expected
        return np.round(np.maximum(0.0, final_preds), 2)
