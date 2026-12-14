"""AdVisor ML Engine — TreeSHAP Attribution & Feature Family Importance Unit Tests.

Enforces:
- TreeSHAP feature families (timing, format, hook, hashtags, niche) sum strictly to 1.0.
- All family values are non-negative.
- Hook rules generation produces valid CI-gated actionable rules.
"""

import numpy as np
import pandas as pd
import pytest

from ml_engine.constants import FEATURE_COLUMNS, FEATURE_FAMILIES
from ml_engine.explain.family_mapping import FamilyMapper
from ml_engine.explain.shap_attribution import ShapExplainer
from ml_engine.inference.artifact_loader import ArtifactLoader
from ml_engine.inference.candidate_grid import CandidateGrid
from ml_engine.inference.hook_rules import HookRulesEngine


@pytest.fixture(scope="module")
def artifacts():
    return ArtifactLoader.load()


def test_family_mapper_sums_to_one():
    """Aggregated family shares must sum strictly to 1.00."""
    # Synthetic feature importance map
    feat_map = {feat: float(i + 1) for i, feat in enumerate(FEATURE_COLUMNS)}

    shares = FamilyMapper.aggregate_family_shares(feat_map)

    assert set(shares.keys()) == set(FEATURE_FAMILIES.keys())
    assert np.isclose(sum(shares.values()), 1.00)
    for fam, val in shares.items():
        assert val >= 0.0


def test_family_mapper_empty_or_zero():
    """All zero importances should gracefully fallback to uniform distribution."""
    feat_map = {feat: 0.0 for feat in FEATURE_COLUMNS}
    shares = FamilyMapper.aggregate_family_shares(feat_map)

    assert np.isclose(sum(shares.values()), 1.00)
    for fam, val in shares.items():
        assert val == 0.20


def test_shap_explainer_real_ensemble(artifacts):
    """TreeSHAP execution on real ensemble outputs valid family distributions."""
    ensemble, encoder, _ = artifacts.get_ensemble_for_goal("engagement_saves")

    grid_df = CandidateGrid.build_grid_dataframe(
        platform="instagram",
        business_niche="fitness",
        follower_count=10000,
        audience_timezone="Africa/Cairo",
    )

    _, X_grid = CandidateGrid.evaluate_grid(
        grid_df=grid_df,
        ensemble=ensemble,
        target_encoder=encoder,
        top_k=5,
    )

    family_importance, shap_matrix = ShapExplainer.explain_grid(
        ensemble=ensemble,
        X_grid=X_grid,
    )

    # SHAP matrix shape must be (504, 18)
    assert shap_matrix.shape == (504, 18)

    # Families sum to 1.00
    fam_sum = (
        family_importance["timing"]
        + family_importance["format"]
        + family_importance["hook"]
        + family_importance["hashtags"]
        + family_importance["niche"]
    )
    assert np.isclose(round(fam_sum, 2), 1.00)

    # Derive hook rules
    rules = HookRulesEngine.derive_rules(shap_matrix=shap_matrix, X_df=X_grid)
    assert isinstance(rules, list)
    assert len(rules) >= 1
    for r in rules:
        assert "rule_id" in r
        assert "feature" in r
        assert "ci95" in r
        assert len(r["ci95"]) == 2
        assert r["ci95"][0] <= r["ci95"][1]
        assert "text" in r
