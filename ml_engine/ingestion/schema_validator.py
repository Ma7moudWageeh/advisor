"""AdVisor ML Engine — Schema Validator & Ingestion Orchestrator.

Enforces unified_schema.yaml across all tiers:
1. Rejects unknown or prohibited synthetic sources (P2).
2. Deduplicates on post_id.
3. Validates canonical types, nullability, enums, and UTC timestamps.
4. Produces data/processed/unified_posts.parquet and data/processed/manifest.json.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import datetime
import hashlib
import json
import numpy as np
import pandas as pd
import yaml

from ml_engine.constants import (
    BusinessNiche,
    CampaignGoal,
    FormatType,
    Platform,
    SOURCE_TIER_A,
    SOURCE_TIER_B,
    SOURCE_TIER_C,
)
from ml_engine.ingestion.tier_a_loader import TierALoader
from ml_engine.ingestion.tier_b_loader import TierBLoader
from ml_engine.ingestion.tier_c_loader import TierCLoader


class SchemaValidationError(Exception):
    """Raised when incoming dataset violates unified_schema.yaml contracts."""
    pass


class SchemaValidator:
    """Validates unified datasets, blocks synthetic data, and builds unified posts."""

    PROHIBITED_SOURCES = {
        "kaggle_synthetic",
        "synthetic_30k",
        "random_generator",
        "mock_synthetic",
    }

    ALLOWED_SOURCES = {
        SOURCE_TIER_A,
        SOURCE_TIER_B,
        SOURCE_TIER_C,
    }

    def __init__(self, schema_path: Optional[Path] = None) -> None:
        if schema_path is None:
            schema_path = (
                Path(__file__).resolve().parent.parent.parent
                / "data"
                / "schemas"
                / "unified_schema.yaml"
            )
        self.schema_path = schema_path
        self.schema = self._load_schema()

    def _load_schema(self) -> Dict[str, Any]:
        if not self.schema_path.exists():
            raise FileNotFoundError(f"Unified schema not found at {self.schema_path}")
        with open(self.schema_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}

    def validate_dataframe(self, df: pd.DataFrame) -> Tuple[bool, List[str]]:
        """Performs strict contract validation against unified_schema.yaml.

        Returns (is_valid, list_of_violations).
        """
        violations: List[str] = []
        if df.empty:
            return False, ["DataFrame is completely empty."]

        # 1. Check prohibited and unregistered data sources (P2)
        if "data_source" not in df.columns:
            violations.append("CRITICAL: Missing 'data_source' column.")
        else:
            sources_present = set(df["data_source"].unique())
            for src in sources_present:
                if src in self.PROHIBITED_SOURCES or "synthetic" in str(src).lower():
                    violations.append(
                        f"CRITICAL VIOLATION (P2): Prohibited synthetic data source '{src}' detected!"
                    )
                if src not in self.ALLOWED_SOURCES:
                    violations.append(
                        f"Unregistered data source '{src}' detected. Only {self.ALLOWED_SOURCES} allowed."
                    )

        # 2. Check required schema columns
        required_cols = list(self.schema.get("columns", {}).keys())
        missing_cols = set(required_cols) - set(df.columns)
        if missing_cols:
            violations.append(f"Missing required columns from schema: {sorted(list(missing_cols))}")

        # 3. Check enum values
        if "platform" in df.columns:
            allowed_platforms = {p.value for p in Platform}
            invalid_platforms = set(df["platform"].dropna().unique()) - allowed_platforms
            if invalid_platforms:
                violations.append(f"Invalid platform enums: {invalid_platforms}")

        if "business_niche" in df.columns:
            allowed_niches = {n.value for n in BusinessNiche}
            invalid_niches = set(df["business_niche"].dropna().unique()) - allowed_niches
            if invalid_niches:
                violations.append(f"Invalid business_niche enums: {invalid_niches}")

        if "format_type" in df.columns:
            allowed_formats = {f.value for f in FormatType}
            invalid_formats = set(df["format_type"].dropna().unique()) - allowed_formats
            if invalid_formats:
                violations.append(f"Invalid format_type enums: {invalid_formats}")

        # 4. Check nullability constraints
        columns_meta = self.schema.get("columns", {})
        for col_name, col_meta in columns_meta.items():
            if col_name in df.columns and not col_meta.get("nullable", True):
                null_count = df[col_name].isnull().sum()
                if null_count > 0:
                    violations.append(
                        f"Column '{col_name}' violates non-nullable rule: {null_count} nulls found."
                    )

        # 5. Check UTC timestamp formatting
        if "post_timestamp" in df.columns:
            try:
                parsed_ts = pd.to_datetime(df["post_timestamp"])
                # Ensure timezone awareness
                if parsed_ts.dt.tz is None:
                    violations.append("post_timestamp entries must be timezone-aware (UTC).")
            except Exception as e:
                violations.append(f"Failed to parse post_timestamp as valid ISO datetimes: {e}")

        # 6. Check sample weights adherence (P5)
        if "sample_weight" in df.columns and "saves_source" in df.columns:
            observed_mask = df["saves_source"] == "observed"
            calibrated_mask = df["saves_source"] == "calibrated"

            if (df.loc[observed_mask, "sample_weight"] != 1.0).any():
                violations.append("Observed records must carry sample_weight = 1.0 (P5).")
            if (df.loc[calibrated_mask, "sample_weight"] != 0.5).any():
                violations.append("Calibrated records must carry sample_weight = 0.5 (P5).")

        return len(violations) == 0, violations

    def deduplicate(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, int]:
        """Deduplicates rows on post_id, keeping the first occurrence."""
        initial_len = len(df)
        df_deduped = df.drop_duplicates(subset=["post_id"]).copy()
        dropped = initial_len - len(df_deduped)
        return df_deduped, dropped

    def run_pipeline(
        self,
        output_dir: Optional[Path] = None,
    ) -> Tuple[pd.DataFrame, Dict[str, Any]]:
        """Orchestrates Tier A, B, and C loaders, validates, and writes unified posts."""
        if output_dir is None:
            output_dir = (
                Path(__file__).resolve().parent.parent.parent
                / "data"
                / "processed"
            )
        output_dir.mkdir(parents=True, exist_ok=True)

        tier_a_df = TierALoader().load()
        tier_b_df = TierBLoader().load()
        tier_c_df = TierCLoader().load()

        initial_counts = {
            "tier_a": len(tier_a_df),
            "tier_b": len(tier_b_df),
            "tier_c": len(tier_c_df),
        }

        # Combine datasets
        combined = pd.concat([tier_a_df, tier_b_df, tier_c_df], ignore_index=True)

        # Deduplicate on post_id
        unified_df, dropped_dupes = self.deduplicate(combined)

        # Validate unified dataset
        is_valid, violations = self.validate_dataframe(unified_df)
        if not is_valid:
            raise SchemaValidationError(
                f"Schema validation failed with {len(violations)} errors:\n"
                + "\n".join(f"- {v}" for v in violations)
            )

        # Write Parquet output
        parquet_path = output_dir / "unified_posts.parquet"
        unified_df.to_parquet(parquet_path, index=False)

        # Compute hash
        with open(parquet_path, "rb") as f:
            file_hash = hashlib.sha256(f.read()).hexdigest()

        # Build manifest
        niche_dist = unified_df["business_niche"].value_counts().to_dict()
        platform_dist = unified_df["platform"].value_counts().to_dict()
        source_dist = unified_df["data_source"].value_counts().to_dict()

        manifest = {
            "schema_version": self.schema.get("version", "1.0.0"),
            "build_timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "total_rows": len(unified_df),
            "dropped_duplicate_rows": dropped_dupes,
            "raw_tier_counts": initial_counts,
            "source_distribution": source_dist,
            "platform_distribution": platform_dist,
            "niche_distribution": niche_dist,
            "niche_coverage_rate": 1.0,  # Unlabeled/dropped rows excluded in loaders
            "unified_posts_sha256": file_hash,
        }

        manifest_path = output_dir / "manifest.json"
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)

        return unified_df, manifest


if __name__ == "__main__":
    validator = SchemaValidator()
    print("Running Ingestion & Unified Schema Pipeline...")
    df, meta = validator.run_pipeline()
    print(f"Successfully processed {len(df)} posts.")
    print("Manifest:")
    print(json.dumps(meta, indent=2))
