"""AdVisor ML Engine — Artifact Loader & Version Resolver.

Resolves and deserializes trained models, encoders, and normalizer statistics.
Verifies schema hash compatibility against FEATURE_COLUMNS before serving.
Reference: docs/04_system_architecture_and_specs.md §1, §2.2 (Stage 8).
"""

from pathlib import Path
from typing import Any, Dict, Optional, Tuple, Union
import hashlib
import json
import joblib

from ml_engine.constants import (
    CampaignGoal,
    FEATURE_COLUMNS,
    TargetMetric,
)
from ml_engine.encoding.target_encoder import SmoothedOofTargetEncoder
from ml_engine.preprocessing.group_normalizer import GroupNormalizer
from ml_engine.training.train_objective import ObjectiveEnsemble


class SchemaMismatchError(Exception):
    """Raised when loaded artifact was trained on a different feature schema."""
    pass


class ModelArtifactBundle:
    """Encapsulates all loaded artifacts for inference."""

    def __init__(
        self,
        version: str,
        schema_hash: str,
        reach_model: ObjectiveEnsemble,
        saves_model: ObjectiveEnsemble,
        loyalty_model: ObjectiveEnsemble,
        encoders: Dict[str, SmoothedOofTargetEncoder],
        normalizer: GroupNormalizer,
        model_card: Dict[str, Any],
    ) -> None:
        self.version = version
        self.schema_hash = schema_hash
        self.reach_model = reach_model
        self.saves_model = saves_model
        self.loyalty_model = loyalty_model
        self.encoders = encoders
        self.normalizer = normalizer
        self.model_card = model_card

    def get_ensemble_for_goal(self, goal: Union[str, CampaignGoal]) -> Tuple[ObjectiveEnsemble, SmoothedOofTargetEncoder, str]:
        """Maps campaign goal to its corresponding LightGBM ensemble and encoder."""
        goal_val = str(goal).lower().replace("campaigngoal.", "")
        if "reach" in goal_val:
            return self.reach_model, self.encoders.get("reach"), TargetMetric.S_REACH.value
        elif "save" in goal_val:
            return self.saves_model, self.encoders.get("saves"), TargetMetric.S_SAVE.value
        elif "loyalty" in goal_val:
            return self.loyalty_model, self.encoders.get("loyalty"), TargetMetric.S_LOYALTY.value
        else:
            # Default to reach
            return self.reach_model, self.encoders.get("reach"), TargetMetric.S_REACH.value


UnionCampaignGoal = Any


class ArtifactLoader:
    """Resolves and loads production model artifacts from the registry."""

    @classmethod
    def compute_current_schema_hash(cls) -> str:
        """Computes current SHA-256 hash of FEATURE_COLUMNS."""
        feature_str = ",".join(FEATURE_COLUMNS)
        return hashlib.sha256(feature_str.encode("utf-8")).hexdigest()[:16]

    @classmethod
    def resolve_artifact_dir(
        cls,
        artifacts_root: Optional[Path] = None,
        version: Optional[str] = None,
    ) -> Path:
        """Resolves the artifact directory path from explicit version or latest pointer."""
        if artifacts_root is None:
            artifacts_root = (
                Path(__file__).resolve().parent.parent
                / "artifacts"
            )

        if version:
            target_dir = artifacts_root / version
            if target_dir.exists():
                return target_dir
            raise FileNotFoundError(f"Requested artifact version '{version}' not found in {artifacts_root}")

        # Check latest_version.txt
        latest_file = artifacts_root / "latest_version.txt"
        if latest_file.exists():
            v_name = latest_file.read_text(encoding="utf-8").strip()
            target_dir = artifacts_root / v_name
            if target_dir.exists():
                return target_dir

        # Fallback to most recent folder matching v*
        v_dirs = sorted([d for d in artifacts_root.glob("v*") if d.is_dir()])
        if v_dirs:
            return v_dirs[-1]

        raise FileNotFoundError(f"No trained artifacts found in {artifacts_root}. Run train_all first.")

    @classmethod
    def load(
        cls,
        artifacts_root: Optional[Path] = None,
        version: Optional[str] = None,
        verify_schema: bool = True,
    ) -> ModelArtifactBundle:
        """Loads and verifies the model artifact bundle."""
        artifact_dir = cls.resolve_artifact_dir(artifacts_root, version)

        # 1. Verify schema hash
        schema_file = artifact_dir / "schema_hash.txt"
        loaded_hash = schema_file.read_text(encoding="utf-8").strip() if schema_file.exists() else "unknown"
        expected_hash = cls.compute_current_schema_hash()

        if verify_schema and loaded_hash != expected_hash:
            raise SchemaMismatchError(
                f"Artifact schema hash '{loaded_hash}' does not match current feature schema '{expected_hash}'."
            )

        # 2. Deserialization
        reach_model = joblib.load(artifact_dir / "reach_models.joblib")
        saves_model = joblib.load(artifact_dir / "saves_models.joblib")
        loyalty_model = joblib.load(artifact_dir / "loyalty_models.joblib")
        encoders = joblib.load(artifact_dir / "encoders.joblib")

        with open(artifact_dir / "normalizer.json", "r", encoding="utf-8") as f:
            normalizer_stats = json.load(f)
        normalizer = GroupNormalizer.from_dict(normalizer_stats)

        with open(artifact_dir / "model_card.json", "r", encoding="utf-8") as f:
            model_card = json.load(f)

        return ModelArtifactBundle(
            version=artifact_dir.name,
            schema_hash=loaded_hash,
            reach_model=reach_model,
            saves_model=saves_model,
            loyalty_model=loyalty_model,
            encoders=encoders,
            normalizer=normalizer,
            model_card=model_card,
        )
