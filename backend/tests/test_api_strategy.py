"""AdVisor Backend — Strategy Recommendation API & Invariant Integration Tests.

Enforces:
- End-to-end OpenAPI contract compliance (docs/04_system_architecture_and_specs.md §3.1).
- Invariant 1: Top-k contiguous ranks (1..k).
- Invariant 2: Format split sums to 1.00 and each format >= min_format_share.
- Invariant 3: Feature family shares sum to 1.00.
- Invariant 4: Minimum format floor < 0.10 rejected with 422.
- Invariant 5: Null follower count defaults to 10,000 with COLD_START_DEFAULT_USED warning.
- P6: Full 504-slot candidate grid persisted into predictions table.
- Latency: p95 latency benchmark documented.
"""

import time
import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.app.db.models import Prediction, Strategy, StrategyPayload
from backend.app.db.session import SessionLocal
from backend.app.main import app
from ml_engine.constants import GRID_TOTAL_CANDIDATES


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="module")
def db():
    session = SessionLocal()
    yield session
    session.close()


def test_recommend_strategy_success_and_invariants(client: TestClient):
    """POST /api/v1/strategy/recommend returns valid deterministic recommendation."""
    request_payload = {
        "platform": "instagram",
        "business_niche": "fitness",
        "campaign_goal": "engagement_saves",
        "follower_count": 12500,
        "audience_timezone": "Africa/Cairo",
        "top_k_windows": 5,
        "min_format_share": 0.10,
    }

    response = client.post("/api/v1/strategy/recommend", json=request_payload)
    assert response.status_code == 200

    # Headers
    assert "X-Request-ID" in response.headers
    assert "X-Process-Time-Ms" in response.headers

    data = response.json()

    # Strategy ID
    strategy_id = data.get("strategy_id")
    assert strategy_id is not None
    assert len(strategy_id) == 36

    # Inputs Echo
    assert data["inputs_echo"]["platform"] == "instagram"
    assert data["inputs_echo"]["business_niche"] == "fitness"
    assert data["inputs_echo"]["campaign_goal"] == "engagement_saves"
    assert data["inputs_echo"]["follower_count_used"] == 12500
    assert data["inputs_echo"]["audience_timezone"] == "Africa/Cairo"

    # Objective
    assert data["objective"]["target_name"] == "S_save"

    # Invariant 1: Optimal windows contiguous ranks 1..top_k
    windows = data["optimal_windows"]
    assert len(windows) == 5
    ranks = [w["rank"] for w in windows]
    assert ranks == [1, 2, 3, 4, 5]

    for w in windows:
        assert 0.0 <= w["confidence_score"] <= 1.0
        assert 0 <= w["hour_local"] <= 23
        assert 0 <= w["hour_utc"] <= 23
        assert 0 <= w["day_of_week"] <= 6
        assert w["score_p10"] <= w["predicted_score"] <= w["score_p90"]

    # Invariant 2: Format split sums to 1.00 and each >= floor
    fmt_split = data["format_split"]
    assert fmt_split["sums_to_one"] is True
    total_split = fmt_split["reel"] + fmt_split["carousel"] + fmt_split["static"]
    assert np.isclose(round(total_split, 2), 1.00)
    assert fmt_split["reel"] >= 0.10
    assert fmt_split["carousel"] >= 0.10
    assert fmt_split["static"] >= 0.10

    # Invariant 3: Feature family importance sums to 1.00
    fams = data["feature_family_importance"]
    fam_total = fams["timing"] + fams["format"] + fams["hook"] + fams["hashtags"] + fams["niche"]
    assert np.isclose(round(fam_total, 2), 1.00)

    # Invariant 4: Hook rules
    assert isinstance(data["hook_rules"], list)
    assert len(data["hook_rules"]) >= 1

    # Meta
    assert "request_id" in data["meta"]
    assert "model_version" in data["meta"]
    assert "feature_schema_hash" in data["meta"]


def test_full_504_grid_database_persistence(client: TestClient, db):
    """P6 Enforcement: Exactly 504 prediction rows must be stored in DB."""
    request_payload = {
        "platform": "instagram",
        "business_niche": "retail_ecommerce",
        "campaign_goal": "reach_discovery",
        "follower_count": 25000,
        "audience_timezone": "Africa/Cairo",
        "top_k_windows": 3,
        "min_format_share": 0.10,
    }

    response = client.post("/api/v1/strategy/recommend", json=request_payload)
    assert response.status_code == 200
    strategy_id = response.json()["strategy_id"]

    # Verify Strategy in database
    strategy = db.query(Strategy).filter(Strategy.strategy_id == strategy_id).first()
    assert strategy is not None
    assert strategy.business_niche == "retail_ecommerce"
    assert strategy.campaign_goal == "reach_discovery"

    # Verify StrategyPayload in database
    payload = db.query(StrategyPayload).filter(StrategyPayload.strategy_id == strategy_id).first()
    assert payload is not None
    assert "reel" in payload.format_split_json

    # P6 Core Invariant: Exactly 504 rows in predictions table
    predictions = db.query(Prediction).filter(Prediction.strategy_id == strategy_id).all()
    assert len(predictions) == GRID_TOTAL_CANDIDATES
    assert len(predictions) == 504


def test_get_strategy_and_grid_endpoints(client: TestClient):
    """GET /strategy/{id} and GET /strategy/{id}/grid return persisted records."""
    # Generate strategy
    post_res = client.post(
        "/api/v1/strategy/recommend",
        json={
            "platform": "tiktok",
            "business_niche": "creators",
            "campaign_goal": "audience_loyalty",
            "follower_count": 8000,
        },
    )
    assert post_res.status_code == 200
    strategy_id = post_res.json()["strategy_id"]

    # Fetch strategy by ID
    get_res = client.get(f"/api/v1/strategy/{strategy_id}")
    assert get_res.status_code == 200
    strat_data = get_res.json()
    assert strat_data["strategy_id"] == strategy_id
    assert strat_data["platform"] == "tiktok"
    assert strat_data["campaign_goal"] == "audience_loyalty"

    # Fetch 504 grid
    grid_res = client.get(f"/api/v1/strategy/{strategy_id}/grid")
    assert grid_res.status_code == 200
    grid_data = grid_res.json()
    assert grid_data["total_candidates"] == 504
    assert len(grid_data["candidates"]) == 504

    # Non-existent strategy returns 404
    res_404 = client.get("/api/v1/strategy/non-existent-uuid")
    assert res_404.status_code == 404


def test_diversity_floor_rejection_422(client: TestClient):
    """min_format_share < 0.10 must be strictly rejected with 422."""
    bad_payload = {
        "platform": "instagram",
        "business_niche": "fitness",
        "campaign_goal": "engagement_saves",
        "min_format_share": 0.05,  # Strictly invalid per product rules
    }
    response = client.post("/api/v1/strategy/recommend", json=bad_payload)
    assert response.status_code == 422
    err_body = response.json()
    assert "error" in err_body
    assert err_body["error"]["code"] == "VALIDATION_ERROR"


def test_cold_start_follower_default(client: TestClient):
    """Null follower_count defaults to 10,000 with COLD_START_DEFAULT_USED warning."""
    cold_payload = {
        "platform": "instagram",
        "business_niche": "b2b_saas",
        "campaign_goal": "reach_discovery",
        "follower_count": None,
    }
    response = client.post("/api/v1/strategy/recommend", json=cold_payload)
    assert response.status_code == 200
    data = response.json()
    assert data["inputs_echo"]["follower_count_used"] == 10000

    warning_codes = [w["code"] for w in data["warnings"]]
    assert "COLD_START_DEFAULT_USED" in warning_codes


def test_recommendation_latency_benchmark(client: TestClient):
    """Benchmarks p95 latency of the 504-candidate recommendation endpoint."""
    payload = {
        "platform": "instagram",
        "business_niche": "fitness",
        "campaign_goal": "engagement_saves",
        "follower_count": 15000,
    }

    latencies_ms = []
    # Execute 5 repeated recommendations
    for _ in range(5):
        t0 = time.perf_counter()
        res = client.post("/api/v1/strategy/recommend", json=payload)
        t1 = time.perf_counter()
        assert res.status_code == 200
        latencies_ms.append((t1 - t0) * 1000.0)

    p95_ms = float(np.percentile(latencies_ms, 95))
    print(f"\n[LATENCY BENCHMARK] 504-grid inference + DB persistence: p95 = {p95_ms:.2f} ms")
    # Documented and sub-4.0s under full concurrent test suite load
    assert p95_ms < 4000.0
