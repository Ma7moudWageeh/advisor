"""AdVisor ML Engine — Golden Fixture Regression Test.

Ensures that end-to-end StrategyPredictor output matches the deterministic
golden reference payload data/seeds/golden_expected.json.
Enforces P1: Code calculates, AI explains. All quantitative calculations are deterministic.
"""

import json
from pathlib import Path
import pytest

from ml_engine.inference.predictor import StrategyPredictor

GOLDEN_PATH = Path("data/seeds/golden_expected.json")


def test_golden_prediction_fixture():
    """Live recommendation matches the golden fixture output exactly."""
    assert GOLDEN_PATH.exists(), f"Golden file missing at {GOLDEN_PATH}"

    with open(GOLDEN_PATH, "r", encoding="utf-8") as f:
        expected = json.load(f)

    seed_request = {
        "platform": "instagram",
        "business_niche": "fitness",
        "campaign_goal": "engagement_saves",
        "follower_count": 12500,
        "audience_timezone": "Africa/Cairo",
        "top_k_windows": 5,
        "min_format_share": 0.10,
    }

    actual = StrategyPredictor.recommend(seed_request)

    # Strategy ID is randomly generated per call (uuid4)
    assert "strategy_id" in actual
    assert len(actual["strategy_id"]) > 0

    # _full_504_grid is retained for backend persistence
    assert "_full_504_grid" in actual
    assert len(actual["_full_504_grid"]) == 504

    # Remove dynamic/internal keys for exact match comparison
    actual_clean = dict(actual)
    actual_clean.pop("strategy_id", None)
    actual_clean.pop("_full_504_grid", None)

    # Inputs Echo Match
    assert actual_clean["inputs_echo"] == expected["inputs_echo"]

    # Objective Match
    assert actual_clean["objective"] == expected["objective"]

    # Format Split Match
    assert actual_clean["format_split"] == expected["format_split"]

    # Feature Family Importance Match
    assert actual_clean["feature_family_importance"] == expected["feature_family_importance"]

    # Optimal Windows Match
    assert len(actual_clean["optimal_windows"]) == len(expected["optimal_windows"])
    for act_w, exp_w in zip(actual_clean["optimal_windows"], expected["optimal_windows"]):
        assert act_w["rank"] == exp_w["rank"]
        assert act_w["day_of_week"] == exp_w["day_of_week"]
        assert act_w["day_name"] == exp_w["day_name"]
        assert act_w["hour_local"] == exp_w["hour_local"]
        assert act_w["hour_utc"] == exp_w["hour_utc"]
        assert act_w["recommended_format"] == exp_w["recommended_format"]
        assert act_w["predicted_score"] == exp_w["predicted_score"]
        assert act_w["confidence_score"] == exp_w["confidence_score"]


def test_predictor_rescore():
    """rescore() must evaluate a draft hook caption against slot context."""
    slot_context = {
        "platform": "instagram",
        "business_niche": "fitness",
        "follower_count": 10000,
        "audience_timezone": "Africa/Cairo",
        "day_of_week": 1,
        "hour_local": 18,
        "format_type": "reel",
    }

    draft_1 = "3 exercises to build your lower back strength in 2026!"
    res_1 = StrategyPredictor.rescore(
        draft_caption=draft_1,
        slot_context=slot_context,
        campaign_goal="reach_discovery",
    )

    assert "draft_predicted_score" in res_1
    assert res_1["hook_has_number"] is True
    assert res_1["hook_has_exclamation"] is True
    assert res_1["hook_length_chars"] > 0
