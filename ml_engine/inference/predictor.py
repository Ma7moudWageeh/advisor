"""AdVisor ML Engine — Unified Deterministic Predictor Facade.

Single point of entry for deterministic strategy recommendations and draft re-scoring.
Enforces P1: Code calculates, AI explains.
Reference: docs/04_system_architecture_and_specs.md §2.1, §2.2 (Stage 8), §3.1.
"""

from typing import Any, Dict, List, Optional
import uuid
import numpy as np
import pandas as pd

from ml_engine.constants import (
    BusinessNiche,
    CampaignGoal,
    COLD_START_FOLLOWER_COUNT,
    DEFAULT_TIMEZONE,
    MIN_FORMAT_SHARE_FLOOR,
    Platform,
    TargetMetric,
)
from ml_engine.explain.shap_attribution import ShapExplainer
from ml_engine.inference.artifact_loader import ArtifactLoader, ModelArtifactBundle
from ml_engine.inference.candidate_grid import CandidateGrid
from ml_engine.inference.format_mix import compute_format_mix
from ml_engine.inference.hook_rules import HookRulesEngine
from ml_engine.inference.window_ranker import WindowRanker
from ml_engine.preprocessing.feature_builder import FeatureBuilder
from ml_engine.preprocessing.group_normalizer import assign_follower_bucket
from ml_engine.preprocessing.hook_extractor import HookExtractor


class StrategyPredictor:
    """Facade for generating deterministic social media publishing strategies."""

    _bundle_cache: Optional[ModelArtifactBundle] = None

    @classmethod
    def get_bundle(cls, force_reload: bool = False) -> ModelArtifactBundle:
        """Cached singleton loader for production model artifacts."""
        if cls._bundle_cache is None or force_reload:
            cls._bundle_cache = ArtifactLoader.load()
        return cls._bundle_cache

    @classmethod
    def recommend(cls, request: Dict[str, Any]) -> Dict[str, Any]:
        """Generates deterministic strategy recommendation over 504-candidate grid search."""
        bundle = cls.get_bundle()

        # 1. Input parsing and validation
        platform = str(request.get("platform", Platform.INSTAGRAM.value)).lower()
        niche = str(request.get("business_niche", BusinessNiche.CREATORS.value)).lower()
        goal = str(request.get("campaign_goal", CampaignGoal.REACH_DISCOVERY.value)).lower()

        raw_followers = request.get("follower_count", None)
        warnings: List[str] = []
        if raw_followers is None:
            follower_count = COLD_START_FOLLOWER_COUNT
            warnings.append("COLD_START_DEFAULT_USED: Follower count defaulted to 10,000.")
        else:
            follower_count = int(raw_followers)

        timezone_name = str(request.get("audience_timezone", DEFAULT_TIMEZONE) or DEFAULT_TIMEZONE)
        top_k = int(request.get("top_k_windows", 5))
        min_floor = float(request.get("min_format_share", MIN_FORMAT_SHARE_FLOOR))
        draft_caption = request.get("draft_caption", None)

        follower_bucket = assign_follower_bucket(follower_count)

        # 2. Select objective ensemble and encoder
        ensemble, encoder, target_name = bundle.get_ensemble_for_goal(goal)

        # 3. Generate and score 504-slot candidate grid
        grid_df = CandidateGrid.build_grid_dataframe(
            platform=platform,
            business_niche=niche,
            follower_count=follower_count,
            audience_timezone=timezone_name,
            draft_caption=draft_caption,
        )

        scored_grid, X_grid = CandidateGrid.evaluate_grid(
            grid_df=grid_df,
            ensemble=ensemble,
            target_encoder=encoder,
            top_k=top_k,
        )

        # 4. Rank optimal windows
        optimal_windows = WindowRanker.rank_top_windows(
            scored_grid_df=scored_grid,
            top_k=top_k,
            audience_timezone=timezone_name,
        )

        # 5. Constrained format mix
        format_split = compute_format_mix(
            scored_grid_df=scored_grid,
            floor=min_floor,
        )

        # 6. TreeSHAP feature family importances
        family_importance, shap_matrix = ShapExplainer.explain_grid(
            ensemble=ensemble,
            X_grid=X_grid,
        )

        # 7. CI-gated hook rules
        hook_rules = HookRulesEngine.derive_rules(
            shap_matrix=shap_matrix,
            X_df=X_grid,
        )

        # 8. Provenance metadata
        model_card = bundle.model_card
        prov_info = model_card.get("data_provenance", {})
        total_data = (
            prov_info.get("tier_a_observed_count", 0)
            + prov_info.get("tier_b_observed_count", 0)
            + prov_info.get("tier_c_calibrated_count", 0)
        )
        obs_total = prov_info.get("tier_a_observed_count", 0) + prov_info.get("tier_b_observed_count", 0)
        obs_share = round(float(obs_total / max(1, total_data)), 2)
        cal_share = round(1.0 - obs_share, 2)

        strategy_id = str(uuid.uuid4())

        # Construct final payload conforming strictly to spec §3.1
        target_formula_map = {
            "S_reach": "ln(1 + Reach / (Followers + 1.0))",
            "S_save": "Saves / (Likes + Saves + 10.0)",
            "S_loyalty": "(3.0 * Shares + 2.0 * Comments) / (Likes + 10.0)",
        }

        return {
            "strategy_id": strategy_id,
            "inputs_echo": {
                "platform": platform,
                "business_niche": niche,
                "campaign_goal": goal,
                "follower_count_used": follower_count,
                "follower_bucket": follower_bucket,
                "audience_timezone": timezone_name,
            },
            "objective": {
                "target_name": target_name,
                "formula": target_formula_map.get(target_name, "Target score formula"),
                "score_unit": "within-group standardized score",
            },
            "optimal_windows": optimal_windows,
            "format_split": format_split,
            "feature_family_importance": family_importance,
            "hook_rules": hook_rules,
            "data_provenance": {
                "observed_data_share": obs_share,
                "calibrated_data_share": cal_share,
                "warnings": warnings,
            },
            "_full_504_grid": scored_grid,  # Preserved for backend DB persistence (P6)
        }

    @classmethod
    def rescore(
        cls,
        draft_caption: str,
        slot_context: Dict[str, Any],
        campaign_goal: str = CampaignGoal.REACH_DISCOVERY.value,
    ) -> Dict[str, Any]:
        """Rescores a specific hook draft against slot context."""
        bundle = cls.get_bundle()
        ensemble, encoder, _ = bundle.get_ensemble_for_goal(campaign_goal)

        # Build single row
        row = dict(slot_context)
        row["caption"] = draft_caption
        row["niche_te"] = encoder.transform(pd.Series([row.get("business_niche", "creators")])).iloc[0]

        X_row = FeatureBuilder.transform_dataframe(pd.DataFrame([row]))
        preds = ensemble.predict(X_row)
        score = float(preds["mean"][0])

        hook_metrics = HookExtractor.extract_metrics(draft_caption)

        return {
            "draft_predicted_score": round(score, 4),
            "hook_length_chars": hook_metrics["hook_length_chars"],
            "hook_has_number": bool(hook_metrics["hook_has_number"]),
            "hook_has_question": bool(hook_metrics["hook_has_question"]),
            "hook_has_exclamation": bool(hook_metrics["hook_has_exclamation"]),
        }
