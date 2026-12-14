"""AdVisor ML Engine — Full Training Orchestrator & Artifact Registry.

Trains three independent LightGBM ensembles (S_reach, S_save, S_loyalty)
with K=10 bagging and quantile intervals (P4).
Serializes models, target encoders, normalizer stats, and model card into
a versioned registry directory: ml_engine/artifacts/v{YYYYMMDD}_{hash}/.
Reference: docs/04_system_architecture_and_specs.md §1, §2.2 (Stage 7), §5 (Phase 4).
"""

from pathlib import Path
from typing import Any, Dict
import datetime
import hashlib
import json
import joblib
import pandas as pd

from ml_engine.config import settings
from ml_engine.constants import (
    FEATURE_COLUMNS,
    TargetMetric,
    WEIGHT_CALIBRATED,
    WEIGHT_OBSERVED,
)
from ml_engine.encoding.target_encoder import SmoothedOofTargetEncoder
from ml_engine.preprocessing.feature_builder import FeatureBuilder
from ml_engine.preprocessing.group_normalizer import GroupNormalizer
from ml_engine.training.cv_splits import AccountGroupKFold
from ml_engine.training.evaluate import evaluate_objective_group_cv
from ml_engine.training.train_objective import train_single_objective


def compute_feature_schema_hash() -> str:
    """
    [WHAT IT DOES]: Generates a 16-character SHA-256 fingerprint hash of the frozen 18 feature names.
    [CASE STUDY / EXAMPLE]: FEATURE_COLUMNS allow-list -> returns exact 16-char hash e.g. "3ff3cb554c9623d6".
    [DEFENSE POINT]: Principle P3 (Zero Leakage) - prevents model inference against mismatched or altered feature columns.
    [SPEAKER CUE (بالعربي)]: البصمة الرقمية دي بتتأكد إن مصفوفة الموديل فيها نفس الـ 18 عمود بالظبط بدون أي تغيير أو تلاعب.
    """
    feature_str = ",".join(FEATURE_COLUMNS)
    return hashlib.sha256(feature_str.encode("utf-8")).hexdigest()[:16]


def train_and_register_all(
    data_path: Path = Path("data/processed/calibrated_posts.parquet"),
    artifacts_root: Path = Path("ml_engine/artifacts"),
    k_bags: int = 10,
    random_seed: int = 42,
) -> Path:
    """
    [WHAT IT DOES]: Trains and persists all 3 independent LightGBM objective ensembles, normalizer, and encoders.
    [CASE STUDY / EXAMPLE]: calibrated_posts.parquet -> outputs versioned directory vYYYYMMDD_hash/ with .joblib models and model_card.json.
    [DEFENSE POINT]: Principle P4 (Three Independent Ensembles) & Principle P6 (Reproducible Model Artifacts).
    [SPEAKER CUE (بالعربي)]: الدالة الرئيسية اللي بتدرب أهداف الحملة التلاتة وتحفظ الموديلات والـ Encoders في الـ Artifacts مع بطاقة الموديل.
    """
    if not data_path.exists():
        raise FileNotFoundError(f"Calibrated dataset not found at {data_path}")

    df = pd.read_parquet(data_path)
    schema_hash = compute_feature_schema_hash()

    # Generate versioned artifact directory: v{YYYYMMDD}_{hash}
    timestamp_str = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d_%H%M%S")
    version_tag = f"v{timestamp_str}_{schema_hash[:6]}"
    artifact_dir = artifacts_root / version_tag
    artifact_dir.mkdir(parents=True, exist_ok=True)

    # 1. Fit Cohort Group Normalizer
    normalizer = GroupNormalizer().fit(df)
    df_normalized = normalizer.transform(df)

    targets = [
        ("reach", TargetMetric.S_REACH.value, f"{TargetMetric.S_REACH.value}_normalized"),
        ("saves", TargetMetric.S_SAVE.value, f"{TargetMetric.S_SAVE.value}_normalized"),
        ("loyalty", TargetMetric.S_LOYALTY.value, f"{TargetMetric.S_LOYALTY.value}_normalized"),
    ]

    splitter = AccountGroupKFold(n_splits=settings.CV_FOLDS, random_state=random_seed)
    cv_splits = splitter.split(df_normalized, account_col="account_id")

    fitted_encoders: Dict[str, SmoothedOofTargetEncoder] = {}
    cv_evaluation_reports: Dict[str, Any] = {}

    for obj_key, raw_target, norm_target in targets:
        print(f"Training ensemble for objective: {obj_key} ({norm_target})...")

        # Evaluate via GroupKFold CV
        eval_report = evaluate_objective_group_cv(
            df_normalized,
            target_col=norm_target,
            n_splits=settings.CV_FOLDS,
            k_bags=k_bags,
            random_seed=random_seed,
        )
        cv_evaluation_reports[obj_key] = eval_report

        # Fit Target Encoder on full data with nested OOF for X construction
        encoder = SmoothedOofTargetEncoder(m=settings.M_SMOOTHING, random_state=random_seed)
        df_target_work = df_normalized.copy()
        df_target_work["niche_te"] = encoder.fit_transform_oof(
            df_target_work["business_niche"],
            df_target_work[norm_target],
            cv_splits,
        )
        fitted_encoders[obj_key] = encoder

        # Build feature matrix X (strictly 18 features)
        X = FeatureBuilder.transform_dataframe(df_target_work)
        y = df_target_work[norm_target]
        weights = df_target_work["sample_weight"]

        # Train final production ensemble
        ensemble = train_single_objective(
            X=X,
            y=y,
            sample_weights=weights,
            target_name=norm_target,
            k_bags=k_bags,
            random_seed=random_seed,
        )

        # Save model artifact: {reach,saves,loyalty}_models.joblib
        model_file = artifact_dir / f"{obj_key}_models.joblib"
        joblib.dump(ensemble, model_file)

    # 2. Save Encoders and Normalizer
    joblib.dump(fitted_encoders, artifact_dir / "encoders.joblib")
    with open(artifact_dir / "normalizer.json", "w", encoding="utf-8") as f:
        json.dump(normalizer.to_dict(), f, indent=2)

    # 3. Save schema hash
    with open(artifact_dir / "schema_hash.txt", "w", encoding="utf-8") as f:
        f.write(schema_hash)

    # 4. Generate Model Card
    model_card = {
        "model_version": version_tag,
        "feature_schema_hash": schema_hash,
        "training_timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "total_posts_trained": len(df),
        "k_bags_per_ensemble": k_bags,
        "features_used": list(FEATURE_COLUMNS),
        "data_provenance": {
            "tier_a_observed_count": int((df["data_source"] == "instagram_insights").sum()),
            "tier_b_observed_count": int((df["data_source"] == "tiktok_public").sum()),
            "tier_c_calibrated_count": int((df["data_source"] == "instagram_public").sum()),
            "sample_weight_observed": WEIGHT_OBSERVED,
            "sample_weight_calibrated": WEIGHT_CALIBRATED,
        },
        "evaluation_metrics": cv_evaluation_reports,
        "operational_limitations": [
            "Trained on organic content only; paid advertising dynamics excluded.",
            "Tier A Insights anchor has small sample (n=119); format effects on calibrated saves are guarded by warnings.",
            "Audience timezone defaults to Africa/Cairo unless specified.",
        ],
    }

    with open(artifact_dir / "model_card.json", "w", encoding="utf-8") as f:
        json.dump(model_card, f, indent=2)

    # Also save pointer to latest artifact
    latest_pointer = artifacts_root / "latest_version.txt"
    with open(latest_pointer, "w", encoding="utf-8") as f:
        f.write(version_tag)

    print(f"Artifact registry generated at: {artifact_dir}")
    return artifact_dir


if __name__ == "__main__":
    train_and_register_all()
