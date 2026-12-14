"""AdVisor ML Engine — Calibration Application Pipeline.

Fits Hurdle saves and Ridge reach models on Tier A (Instagram Insights anchor),
predicts and imputes missing targets for Tier C (Public Instagram metadata),
and enforces data provenance and sample weights (P5).
Exports: data/processed/calibrated_posts.parquet.
Reference: docs/04_system_architecture_and_specs.md §2.2 (Stage 3), §5 (Phase 3).
"""

from pathlib import Path
from typing import Dict, Optional, Tuple
import json
import numpy as np
import pandas as pd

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
from ml_engine.preprocessing.group_normalizer import GroupNormalizer
from ml_engine.preprocessing.target_builder import TargetBuilder


class CalibrationPipeline:
    """Orchestrates calibration model fitting on Tier A and target imputation on Tier C."""

    def __init__(self, data_path: Optional[Path] = None) -> None:
        if data_path is None:
            data_path = (
                Path(__file__).resolve().parent.parent.parent
                / "data"
                / "processed"
                / "features_preprocessed.parquet"
            )
        self.data_path = data_path
        self.saves_model = HurdleSavesModel()
        self.reach_model = RidgeReachModel()

    def run(self, output_dir: Optional[Path] = None) -> Tuple[pd.DataFrame, Dict[str, float]]:
        """Fits on Tier A, imputes Tier C, recomputes targets, and saves calibrated_posts.parquet."""
        if output_dir is None:
            output_dir = self.data_path.parent
        output_dir.mkdir(parents=True, exist_ok=True)

        if not self.data_path.exists():
            raise FileNotFoundError(f"Processed features not found at {self.data_path}")

        df = pd.read_parquet(self.data_path)

        # 1. Filter Tier A for fitting
        tier_a_mask = df["data_source"] == SOURCE_TIER_A
        tier_c_mask = df["data_source"] == SOURCE_TIER_C
        tier_b_mask = df["data_source"] == SOURCE_TIER_B

        df_a = df[tier_a_mask].copy()
        X_a = extract_calibration_features(df_a)

        # 2. Fit Hurdle saves model and Ridge reach model strictly on Tier A
        self.saves_model.fit(X_a, df_a["saves"])
        self.reach_model.fit(X_a, df_a["reach"])

        sigma_saves = self.saves_model.calibration_sigma
        sigma_reach = self.reach_model.calibration_sigma

        # 3. Impute Tier C rows
        if tier_c_mask.any():
            df_c = df[tier_c_mask].copy()
            X_c = extract_calibration_features(df_c)

            imputed_saves = self.saves_model.predict(X_c)
            imputed_reach = self.reach_model.predict(X_c)

            df.loc[tier_c_mask, "saves"] = imputed_saves
            df.loc[tier_c_mask, "reach"] = imputed_reach
            df.loc[tier_c_mask, "saves_source"] = METRIC_SOURCE_CALIBRATED
            df.loc[tier_c_mask, "reach_source"] = METRIC_SOURCE_CALIBRATED
            df.loc[tier_c_mask, "sample_weight"] = WEIGHT_CALIBRATED

        # 4. Invariant checks on Tier A & Tier B (P5)
        df.loc[tier_a_mask, "saves_source"] = METRIC_SOURCE_OBSERVED
        df.loc[tier_a_mask, "reach_source"] = METRIC_SOURCE_OBSERVED
        df.loc[tier_a_mask, "sample_weight"] = WEIGHT_OBSERVED

        df.loc[tier_b_mask, "saves_source"] = METRIC_SOURCE_OBSERVED
        df.loc[tier_b_mask, "reach_source"] = METRIC_SOURCE_OBSERVED
        df.loc[tier_b_mask, "sample_weight"] = WEIGHT_OBSERVED

        # 5. Record calibration sigmas
        df["calibration_sigma_saves"] = sigma_saves
        df["calibration_sigma_reach"] = sigma_reach

        # 6. Recompute targets now that all rows have non-null saves & reach
        recomputed_targets = []
        for _, row in df.iterrows():
            recomputed_targets.append(TargetBuilder.compute_targets_for_row(row))
        targets_df = pd.DataFrame(recomputed_targets, index=df.index)

        df["S_reach"] = targets_df["S_reach"]
        df["S_save"] = targets_df["S_save"]
        df["S_loyalty"] = targets_df["S_loyalty"]

        # 7. Recompute group normalized target scores
        normalizer = GroupNormalizer().fit(df)
        df = normalizer.transform(df)

        # 8. Export to calibrated_posts.parquet
        output_parquet = output_dir / "calibrated_posts.parquet"
        df.to_parquet(output_parquet, index=False)

        telemetry = {
            "n_tier_a": int(tier_a_mask.sum()),
            "n_tier_b": int(tier_b_mask.sum()),
            "n_tier_c": int(tier_c_mask.sum()),
            "total_posts": len(df),
            "calibration_sigma_saves": round(sigma_saves, 4),
            "calibration_sigma_reach": round(sigma_reach, 4),
            "smearing_factor_saves": round(self.saves_model.smearing_factor, 4),
            "smearing_factor_reach": round(self.reach_model.smearing_factor, 4),
            "is_saves_fallback_ols": self.saves_model.is_fallback_ols_only,
        }

        telemetry_path = output_dir / "calibration_manifest.json"
        with open(telemetry_path, "w", encoding="utf-8") as f:
            json.dump(telemetry, f, indent=2)

        return df, telemetry


if __name__ == "__main__":
    pipeline = CalibrationPipeline()
    print("Running Calibration & Imputation Pipeline...")
    calibrated_df, meta = pipeline.run()
    print(f"Calibrated dataset written: {len(calibrated_df)} posts.")
    print("Telemetry:")
    print(json.dumps(meta, indent=2))
