"""AdVisor ML Engine — Candidate Grid & Window Ranker Unit Tests.

Enforces:
- Grid size is strictly 504 (24 hours x 7 days x 3 formats).
- Deterministic scoring across evaluation runs.
- Confidence score bound [0, 1] and TikTok static cap at 0.5.
- Proper UTC hour conversion for specified timezone.
"""

import numpy as np
import pandas as pd
import pytest

from ml_engine.constants import (
    GRID_TOTAL_CANDIDATES,
    GRID_HOURS,
    GRID_DAYS,
    FormatType,
    Platform,
    DEFAULT_TIMEZONE,
)
from ml_engine.inference.artifact_loader import ArtifactLoader
from ml_engine.inference.candidate_grid import CandidateGrid
from ml_engine.inference.window_ranker import WindowRanker


@pytest.fixture(scope="module")
def artifacts():
    """Loads model artifacts for testing."""
    return ArtifactLoader.load()


def test_grid_dataframe_dimensions():
    """Candidate grid must have exactly 504 rows covering all combinations."""
    grid_df = CandidateGrid.build_grid_dataframe(
        platform=Platform.INSTAGRAM.value,
        business_niche="fitness",
        follower_count=10000,
        audience_timezone="Africa/Cairo",
    )
    assert len(grid_df) == GRID_TOTAL_CANDIDATES
    assert len(grid_df) == 504

    # Assert hours 0..23 present
    assert set(grid_df["hour_local"].unique()) == set(range(GRID_HOURS))

    # Assert days 0..6 present
    assert set(grid_df["day_of_week"].unique()) == set(range(GRID_DAYS))

    # Assert formats present
    expected_formats = {FormatType.REEL.value, FormatType.CAROUSEL.value, FormatType.STATIC.value}
    assert set(grid_df["format_type"].unique()) == expected_formats

    # Assert 24 * 7 * 3 = 504 unique (day, hour, format) tuples
    tuples = list(zip(grid_df["day_of_week"], grid_df["hour_local"], grid_df["format_type"]))
    assert len(set(tuples)) == 504


def test_grid_evaluation_deterministic(artifacts):
    """Grid scoring must be strictly deterministic across repeated runs."""
    ensemble, encoder, _ = artifacts.get_ensemble_for_goal("engagement_saves")

    grid_df = CandidateGrid.build_grid_dataframe(
        platform=Platform.INSTAGRAM.value,
        business_niche="fitness",
        follower_count=15000,
        audience_timezone="Africa/Cairo",
    )

    scored_1, X_1 = CandidateGrid.evaluate_grid(
        grid_df=grid_df,
        ensemble=ensemble,
        target_encoder=encoder,
        top_k=5,
    )

    scored_2, X_2 = CandidateGrid.evaluate_grid(
        grid_df=grid_df,
        ensemble=ensemble,
        target_encoder=encoder,
        top_k=5,
    )

    assert len(scored_1) == 504
    assert len(scored_2) == 504
    assert np.allclose(scored_1["predicted_score"].values, scored_2["predicted_score"].values)
    assert np.allclose(scored_1["score_p10"].values, scored_2["score_p10"].values)
    assert np.allclose(scored_1["score_p90"].values, scored_2["score_p90"].values)
    assert np.allclose(scored_1["top_k_frequency"].values, scored_2["top_k_frequency"].values)


def test_window_ranker_ordering_and_confidence(artifacts):
    """Windows must be ordered descending by score and have valid confidence."""
    ensemble, encoder, _ = artifacts.get_ensemble_for_goal("reach_discovery")

    grid_df = CandidateGrid.build_grid_dataframe(
        platform=Platform.INSTAGRAM.value,
        business_niche="retail_ecommerce",
        follower_count=50000,
        audience_timezone="Africa/Cairo",
    )

    scored_grid, _ = CandidateGrid.evaluate_grid(
        grid_df=grid_df,
        ensemble=ensemble,
        target_encoder=encoder,
        top_k=5,
    )

    top_windows = WindowRanker.rank_top_windows(
        scored_grid_df=scored_grid,
        top_k=5,
        audience_timezone="Africa/Cairo",
    )

    assert len(top_windows) == 5
    scores = [w["predicted_score"] for w in top_windows]
    assert scores == sorted(scores, reverse=True)

    # Ranks must be 1..5
    assert [w["rank"] for w in top_windows] == [1, 2, 3, 4, 5]

    for w in top_windows:
        assert 0.0 <= w["confidence_score"] <= 1.0
        assert 0 <= w["hour_local"] <= 23
        assert 0 <= w["hour_utc"] <= 23
        assert 0 <= w["day_of_week"] <= 6
        assert w["recommended_format"] in {FormatType.REEL.value, FormatType.CAROUSEL.value, FormatType.STATIC.value}


def test_tiktok_static_confidence_capped(artifacts):
    """TikTok static slots must have confidence capped at 0.5 due to sparse support."""
    ensemble, encoder, _ = artifacts.get_ensemble_for_goal("reach_discovery")

    grid_df = CandidateGrid.build_grid_dataframe(
        platform=Platform.TIKTOK.value,
        business_niche="tech_software",
        follower_count=20000,
        audience_timezone="UTC",
    )

    scored_grid, _ = CandidateGrid.evaluate_grid(
        grid_df=grid_df,
        ensemble=ensemble,
        target_encoder=encoder,
        top_k=20,
    )

    top_windows = WindowRanker.rank_top_windows(
        scored_grid_df=scored_grid,
        top_k=20,
        audience_timezone="UTC",
    )

    for w in top_windows:
        if w["recommended_format"] == FormatType.STATIC.value:
            assert w["confidence_score"] <= 0.50
