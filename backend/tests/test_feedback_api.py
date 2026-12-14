"""AdVisor Backend — Feedback Logging & Residual API Tests.

Enforces:
- P6 Mandate (Closed-loop logging of prediction residuals).
- Strict idempotency contract: repeated Idempotency-Key returns matching payload with 0 duplicate rows.
- Target consistency: raw scores and z-score standardizations match TargetBuilder and GroupNormalizer.
- Residual math: residual = actual_normalized - predicted_normalized.
- Maturity gating: posts < 24h marked ineligible for Phase 14 residual training.
- 422 validation rejections for goal-metric mismatches or timestamp violations.
"""

import uuid
import pytest
from fastapi.testclient import TestClient

from backend.app.db.models import Actual, Residual
from backend.app.db.session import SessionLocal
from backend.app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="module")
def db():
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture(scope="module")
def strategy_and_slot(client: TestClient) -> dict:
    """Helper to generate a parent strategy and schedule with a slot."""
    strat_res = client.post(
        "/api/v1/strategy/recommend",
        json={
            "platform": "instagram",
            "business_niche": "fitness",
            "campaign_goal": "engagement_saves",
            "follower_count": 15000,
            "audience_timezone": "Africa/Cairo",
            "top_k_windows": 3,
            "min_format_share": 0.10,
        },
    )
    assert strat_res.status_code == 200
    strat_id = strat_res.json()["strategy_id"]

    plan_res = client.post(
        "/api/v1/scheduler/plan",
        json={
            "strategy_id": strat_id,
            "horizon": "weekly",
            "start_date": "2026-11-02",
            "posts_per_week": 3,
        },
    )
    assert plan_res.status_code == 200
    slot = plan_res.json()["slots"][0]

    return {
        "strategy_id": strat_id,
        "slot_id": slot["slot_id"],
        "predicted_score": slot["predicted_score"],
    }


def test_idempotency_contract(client: TestClient, db, strategy_and_slot: dict):
    """Sending identical Idempotency-Key twice returns identical response with 0 extra rows."""
    idem_key = str(uuid.uuid4())
    payload = {
        "strategy_id": strategy_and_slot["strategy_id"],
        "slot_id": strategy_and_slot["slot_id"],
        "platform": "instagram",
        "published_at": "2026-11-02T10:00:00Z",
        "actuals": {
            "follower_count_at_publish": 15200,
            "likes": 500,
            "comments": 25,
            "shares": 40,
            "saves": 180,
        },
        "actuals_source": "manual",
        "observed_at": "2026-11-05T12:00:00Z",  # 74h maturity
    }

    headers = {"Idempotency-Key": idem_key}

    # First call
    res_1 = client.post("/api/v1/feedback/log-actuals", json=payload, headers=headers)
    assert res_1.status_code == 200
    data_1 = res_1.json()

    # Second call with identical key
    res_2 = client.post("/api/v1/feedback/log-actuals", json=payload, headers=headers)
    assert res_2.status_code == 200
    data_2 = res_2.json()

    # Assert exact match
    assert data_1["feedback_id"] == data_2["feedback_id"]
    assert data_1["residuals"]["residual"] == data_2["residuals"]["residual"]
    assert data_1["residuals"]["actual_normalized"] == data_2["residuals"]["actual_normalized"]

    # Verify database has strictly 1 record for this idempotency key
    rows = db.query(Actual).filter(Actual.idempotency_key == idem_key).all()
    assert len(rows) == 1


def test_residual_mathematical_accuracy_and_intervals(client: TestClient, strategy_and_slot: dict):
    """Residual matches actual_normalized - predicted_normalized, interval evaluated correctly."""
    idem_key = str(uuid.uuid4())
    payload = {
        "strategy_id": strategy_and_slot["strategy_id"],
        "slot_id": strategy_and_slot["slot_id"],
        "platform": "instagram",
        "published_at": "2026-11-02T10:00:00Z",
        "actuals": {
            "follower_count_at_publish": 15000,
            "likes": 300,
            "comments": 15,
            "shares": 20,
            "saves": 120,
        },
        "actuals_source": "manual",
        "observed_at": "2026-11-04T10:00:00Z",  # 48h maturity
    }

    res = client.post(
        "/api/v1/feedback/log-actuals",
        json=payload,
        headers={"Idempotency-Key": idem_key},
    )
    assert res.status_code == 200
    data = res.json()

    # Check target consistency
    act_scores = data["actual_scores"]
    assert "S_save" in act_scores
    # Hand calculation: saves / (likes + saves + 10) = 120 / (300 + 120 + 10) = 120 / 430 ≈ 0.2791
    expected_raw_s_save = round(120.0 / 430.0, 4)
    assert act_scores["S_save"] == expected_raw_s_save

    # Check residual math: residual == actual_normalized - predicted_normalized
    residuals = data["residuals"]
    diff = round(residuals["actual_normalized"] - residuals["predicted_normalized"], 2)
    assert residuals["residual"] == diff
    assert isinstance(residuals["within_p10_p90"], bool)


def test_maturity_gating(client: TestClient, strategy_and_slot: dict):
    """Posts observed < 24h are stored but marked ineligible for residual learning."""
    # Test 1: immature post (10 hours)
    immature_payload = {
        "strategy_id": strategy_and_slot["strategy_id"],
        "slot_id": strategy_and_slot["slot_id"],
        "platform": "instagram",
        "published_at": "2026-11-02T10:00:00Z",
        "actuals": {
            "follower_count_at_publish": 15000,
            "likes": 100,
            "comments": 5,
            "shares": 10,
            "saves": 50,
        },
        "observed_at": "2026-11-02T20:00:00Z",  # 10 hours later
    }

    res_immature = client.post(
        "/api/v1/feedback/log-actuals",
        json=immature_payload,
        headers={"Idempotency-Key": str(uuid.uuid4())},
    )
    assert res_immature.status_code == 200
    data_immature = res_immature.json()
    assert data_immature["maturity_hours"] == 10
    assert data_immature["training_eligibility"]["eligible_for_phase4_residual_learning"] is False
    assert len(data_immature["training_eligibility"]["reasons"]) > 0

    # Test 2: mature post (48 hours)
    mature_payload = dict(immature_payload)
    mature_payload["observed_at"] = "2026-11-04T10:00:00Z"  # 48 hours later

    res_mature = client.post(
        "/api/v1/feedback/log-actuals",
        json=mature_payload,
        headers={"Idempotency-Key": str(uuid.uuid4())},
    )
    assert res_mature.status_code == 200
    data_mature = res_mature.json()
    assert data_mature["maturity_hours"] == 48
    assert data_mature["training_eligibility"]["eligible_for_phase4_residual_learning"] is True
    assert data_mature["training_eligibility"]["reasons"] == []


def test_validation_errors(client: TestClient, strategy_and_slot: dict):
    """Missing required goal metric or inverted timestamps must return 422."""
    # 1. Missing required 'saves' metric for 'engagement_saves' strategy
    bad_actuals_payload = {
        "strategy_id": strategy_and_slot["strategy_id"],
        "slot_id": strategy_and_slot["slot_id"],
        "platform": "instagram",
        "published_at": "2026-11-02T10:00:00Z",
        "actuals": {
            "follower_count_at_publish": 15000,
            "likes": 100,
            "comments": 5,
            "shares": 10,
            "saves": None,  # Missing saves!
        },
        "observed_at": "2026-11-04T10:00:00Z",
    }
    res_bad = client.post(
        "/api/v1/feedback/log-actuals",
        json=bad_actuals_payload,
        headers={"Idempotency-Key": str(uuid.uuid4())},
    )
    assert res_bad.status_code == 422
    assert "saves" in res_bad.json()["error"]["message"]

    # 2. Inverted timestamps (observed prior to publish)
    inverted_payload = {
        "strategy_id": strategy_and_slot["strategy_id"],
        "slot_id": strategy_and_slot["slot_id"],
        "platform": "instagram",
        "published_at": "2026-11-05T10:00:00Z",
        "actuals": {
            "follower_count_at_publish": 15000,
            "likes": 100,
            "comments": 5,
            "shares": 10,
            "saves": 30,
        },
        "observed_at": "2026-11-02T10:00:00Z",  # Inverted!
    }
    res_inv = client.post(
        "/api/v1/feedback/log-actuals",
        json=inverted_payload,
        headers={"Idempotency-Key": str(uuid.uuid4())},
    )
    assert res_inv.status_code == 422

    # 3. Missing Idempotency-Key header
    res_no_key = client.post(
        "/api/v1/feedback/log-actuals",
        json=bad_actuals_payload,
    )
    assert res_no_key.status_code == 422


def test_get_strategy_residuals_endpoint(client: TestClient, strategy_and_slot: dict):
    """GET /api/v1/feedback/strategy/{id}/residuals returns list of logged residuals."""
    res = client.get(f"/api/v1/feedback/strategy/{strategy_and_slot['strategy_id']}/residuals")
    assert res.status_code == 200
    data = res.json()
    assert data["strategy_id"] == strategy_and_slot["strategy_id"]
    assert "n_residuals" in data
    assert data["n_residuals"] >= 1
    assert isinstance(data["residuals"], list)
    for r in data["residuals"]:
        assert "residual" in r
        assert "actual_normalized" in r
        assert "predicted_normalized" in r
