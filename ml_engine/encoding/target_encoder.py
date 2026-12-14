"""AdVisor ML Engine — Smoothed Out-of-Fold Target Encoder.

Calculates smoothed target encoding for business_niche:
    TE(c) = (n_c * mean_y_c + m * global_mean_y) / (n_c + m), with m in [10, 20].
Enforces nested Out-of-Fold (OOF) encoding during training to prevent target leakage.
Reference: docs/04_system_architecture_and_specs.md §2.2 (Stage 6), §5 (Phase 4).
"""

from typing import Any, Dict, Optional
import numpy as np
import pandas as pd
from sklearn.model_selection import KFold


class SmoothedOofTargetEncoder:
    """Smoothed Out-of-Fold Target Encoder for categorical features (business_niche)."""

    def __init__(self, m: float = 20.0, random_state: int = 42) -> None:
        self.m = float(m)
        self.random_state = random_state
        self.global_mean_: float = 0.0
        self.encoding_map_: Dict[str, float] = {}

    def fit(self, categories: pd.Series, targets: pd.Series) -> "SmoothedOofTargetEncoder":
        """Fits full-dataset mapping for inference time."""
        cat_arr = categories.astype(str)
        y_arr = np.asarray(targets, dtype=float)

        valid_mask = ~np.isnan(y_arr)
        cat_valid = cat_arr[valid_mask]
        y_valid = y_arr[valid_mask]

        if len(y_valid) == 0:
            self.global_mean_ = 0.0
            self.encoding_map_ = {}
            return self

        self.global_mean_ = float(np.mean(y_valid))

        stats = pd.DataFrame({"cat": cat_valid, "y": y_valid}).groupby("cat")["y"].agg(["count", "mean"])
        self.encoding_map_ = {}
        for cat_name, row in stats.iterrows():
            n_c = float(row["count"])
            mean_c = float(row["mean"])
            te_val = (n_c * mean_c + self.m * self.global_mean_) / (n_c + self.m)
            self.encoding_map_[str(cat_name)] = round(te_val, 6)

        return self

    def transform(self, categories: pd.Series) -> pd.Series:
        """Transforms categories using learned mapping (fallback to global_mean)."""
        cat_arr = categories.astype(str)
        return cat_arr.map(lambda c: self.encoding_map_.get(c, self.global_mean_)).astype(float)

    def fit_transform_oof(
        self,
        categories: pd.Series,
        targets: pd.Series,
        cv_splits: Any,
    ) -> pd.Series:
        """Performs nested OOF target encoding across cross-validation splits.

        Guarantees that no row sees its own target label during training.
        Also fits the full mapping for subsequent inference.
        """
        cat_series = categories.astype(str).reset_index(drop=True)
        y_arr = np.asarray(targets, dtype=float)
        oof_encoded = np.full(len(cat_series), fill_value=np.nan, dtype=float)

        for train_idx, val_idx in cv_splits:
            train_cats = cat_series.iloc[train_idx]
            train_targets = y_arr[train_idx]

            fold_encoder = SmoothedOofTargetEncoder(m=self.m, random_state=self.random_state)
            fold_encoder.fit(train_cats, pd.Series(train_targets))

            val_cats = cat_series.iloc[val_idx]
            oof_encoded[val_idx] = fold_encoder.transform(val_cats)

        # Also fit on full data for inference persistence
        self.fit(categories, targets)

        return pd.Series(oof_encoded, index=categories.index, name="niche_te")

    def to_dict(self) -> Dict[str, Any]:
        """Serializes encoder parameters for joblib / artifact registry."""
        return {
            "m": self.m,
            "global_mean": round(self.global_mean_, 6),
            "encoding_map": self.encoding_map_,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SmoothedOofTargetEncoder":
        """Instantiates encoder from serialized dictionary."""
        encoder = cls(m=data.get("m", 20.0))
        encoder.global_mean_ = data.get("global_mean", 0.0)
        encoder.encoding_map_ = data.get("encoding_map", {})
        return encoder
