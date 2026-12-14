"""AdVisor ML Engine — TreeSHAP Attribution & Family Importance Service.

Computes TreeSHAP feature contributions across bagged LightGBM ensembles
using high-performance native tree traversal, aggregated by feature families.
Reference: docs/04_system_architecture_and_specs.md §2.2 (Stage 10), §3.1.
"""

from typing import Any, Dict, Tuple
import numpy as np
import pandas as pd

from ml_engine.constants import FEATURE_COLUMNS
from ml_engine.explain.family_mapping import FamilyMapper
from ml_engine.training.train_objective import ObjectiveEnsemble


class ShapExplainer:
    """Computes exact TreeSHAP attributions across bagged LightGBM trees."""

    @classmethod
    def explain_grid(
        cls,
        ensemble: ObjectiveEnsemble,
        X_grid: pd.DataFrame,
    ) -> Tuple[Dict[str, Any], np.ndarray]:
        """Calculates mean |SHAP| family importances across all K bagged models.

        Returns:
            (family_importance_dict, mean_shap_matrix_shape_N_by_18)
        """
        k_bags = len(ensemble.bagged_models)
        if k_bags == 0:
            raise RuntimeError("Ensemble contains no trained bag models.")

        n_samples = len(X_grid)
        n_features = len(FEATURE_COLUMNS)

        all_shap_matrices = []

        # Predict contributions for each bag
        for model in ensemble.bagged_models:
            # Native TreeSHAP computation via LightGBM C++ core (returns shape N x (n_features + 1))
            contribs = model.predict(X_grid, pred_contrib=True)
            # The first n_features columns are feature SHAP values; the last column is the base value
            feat_shap = contribs[:, :n_features]
            all_shap_matrices.append(feat_shap)

        # Average SHAP values across bags
        mean_shap_matrix = np.mean(all_shap_matrices, axis=0)  # shape (504, 18)

        # Feature-level mean absolute SHAP
        mean_abs_per_feature = np.mean(np.abs(mean_shap_matrix), axis=0)
        feature_importance_map = {
            feat_name: float(mean_abs_per_feature[idx])
            for idx, feat_name in enumerate(FEATURE_COLUMNS)
        }

        # Aggregate into normalized family shares
        family_shares = FamilyMapper.aggregate_family_shares(feature_importance_map)

        result_dict: Dict[str, Any] = {
            "method": "TreeSHAP mean |value|, normalized",
            "timing": family_shares["timing"],
            "format": family_shares["format"],
            "hook": family_shares["hook"],
            "hashtags": family_shares["hashtags"],
            "niche": family_shares["niche"],
        }

        return result_dict, mean_shap_matrix
