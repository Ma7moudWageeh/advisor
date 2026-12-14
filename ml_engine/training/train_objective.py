"""AdVisor ML Engine — Single Objective Ensemble Trainer.

Trains K=10 bagged LightGBM mean regressors + P10/P90 quantile heads
for one independent campaign target objective (P4).
Reference: docs/04_system_architecture_and_specs.md §2.2 (Stage 7).
"""

from typing import Any, Dict, List, Optional
import lightgbm as lgb
import numpy as np
import pandas as pd

from ml_engine.constants import TargetMetric


class ObjectiveEnsemble:
    """Bagged LightGBM ensemble with quantile interval heads."""

    def __init__(
        self,
        target_name: str,
        k_bags: int = 10,
        alpha_low: float = 0.10,
        alpha_high: float = 0.90,
    ) -> None:
        self.target_name = target_name
        self.k_bags = k_bags
        self.alpha_low = alpha_low
        self.alpha_high = alpha_high

        self.bagged_models: List[lgb.LGBMRegressor] = []
        self.quantile_p10: Optional[lgb.LGBMRegressor] = None
        self.quantile_p90: Optional[lgb.LGBMRegressor] = None

    def predict(self, X: pd.DataFrame) -> Dict[str, np.ndarray]:
        """
        [WHAT IT DOES]: Generates bagged mean predictions, P10 lower bound, P90 upper bound, and individual bag predictions.
        [CASE STUDY / EXAMPLE]: 504 grid candidates -> returns {"mean": array(504), "p10": array(504), "p90": array(504), "bag_preds": array(504, 10)}.
        [DEFENSE POINT]: Monotonicity adjustment enforces strict ordering: p10 <= mean <= p90.
        [SPEAKER CUE (بالعربي)]: الدالة دي بتطلع متوسط الـ 10 موديلات ومجال الثقة [P10, P90]، وبتضمن إن P10 أصغر من أو يساوي الـ Mean دايماً.
        """
        if not self.bagged_models:
            raise RuntimeError(f"Ensemble for '{self.target_name}' is not trained.")

        # Compute predictions across all K bags
        all_bag_preds = np.column_stack([
            model.predict(X) for model in self.bagged_models
        ])
        mean_preds = np.mean(all_bag_preds, axis=1)

        # Quantile head predictions (80% confidence interval: [P10, P90])
        p10_preds = self.quantile_p10.predict(X) if self.quantile_p10 else mean_preds - 0.2
        p90_preds = self.quantile_p90.predict(X) if self.quantile_p90 else mean_preds + 0.2

        # Monotonicity adjustment: ensure p10 <= mean <= p90
        adj_p10 = np.minimum(p10_preds, mean_preds)
        adj_p90 = np.maximum(p90_preds, mean_preds)

        return {
            "mean": np.round(mean_preds, 4),
            "p10": np.round(adj_p10, 4),
            "p90": np.round(adj_p90, 4),
            "bag_preds": np.round(all_bag_preds, 4),
        }


def train_single_objective(
    X: pd.DataFrame,
    y: pd.Series,
    sample_weights: pd.Series,
    target_name: str,
    k_bags: int = 10,
    random_seed: int = 42,
) -> ObjectiveEnsemble:
    """
    [WHAT IT DOES]: Trains K=10 bagged LightGBM mean regressors + 2 quantile models (P10 & P90) on weighted data.
    [CASE STUDY / EXAMPLE]: 1,000 training rows -> trains 10 diverse models with 85% row/column subsampling + 2 quantile models.
    [DEFENSE POINT]: Principle P4 & P5 - Independent ensemble with differential sample weights (Tier A/B=1.0, Tier C=0.5).
    [SPEAKER CUE (بالعربي)]: بندرب 10 موديلات LightGBM بـ Bagging وموديلين Quantile للحدود [P10, P90]، مع تطبيق أوزان البيانات P5.
    """
    ensemble = ObjectiveEnsemble(target_name=target_name, k_bags=k_bags)

    # Base LightGBM parameters tuned for stability on small-to-medium tabular sets
    base_params = {
        "n_estimators": 60,         # 60 boosting trees prevents overfitting on medium tabular data
        "learning_rate": 0.05,      # Conservative learning rate ensures smooth gradient convergence
        "max_depth": 4,             # Max tree depth of 4 limits complex noisy feature interactions
        "num_leaves": 15,           # 15 leaves <= 2^4 (16) enforces balanced tree growth
        "min_child_samples": 5,     # Minimum 5 samples per leaf prevents isolation of individual noise rows
        "verbose": -1,              # Suppresses verbose C++ LightGBM logging
    }

    # 1. Train K bagged mean models with diverse seeds and subsampling
    for bag_idx in range(k_bags):
        seed = random_seed + (bag_idx * 17)
        model = lgb.LGBMRegressor(
            **base_params,
            random_state=seed,
            subsample=0.85,         # Randomly samples 85% of rows to inject variance reduction
            subsample_freq=1,        # Subsamples rows at every tree iteration
            colsample_bytree=0.85,  # Randomly samples 85% of features to avoid relying on a single feature
        )
        # sample_weight applies P5 provenance: 1.0 for observed data, 0.5 for calibrated data
        model.fit(X, y, sample_weight=sample_weights)
        ensemble.bagged_models.append(model)

    # 2. Train Quantile P10 (Lower bound: 10th percentile via asymmetric pinball loss)
    p10_model = lgb.LGBMRegressor(
        **base_params,
        objective="quantile",       # Quantile regression loss
        alpha=0.10,                 # 10% lower bound
        random_state=random_seed + 101,
    )
    p10_model.fit(X, y, sample_weight=sample_weights)
    ensemble.quantile_p10 = p10_model

    # 3. Train Quantile P90 (Upper bound: 90th percentile via asymmetric pinball loss)
    p90_model = lgb.LGBMRegressor(
        **base_params,
        objective="quantile",       # Quantile regression loss
        alpha=0.90,                 # 90% upper bound
        random_state=random_seed + 102,
    )
    p90_model.fit(X, y, sample_weight=sample_weights)
    ensemble.quantile_p90 = p90_model

    return ensemble
