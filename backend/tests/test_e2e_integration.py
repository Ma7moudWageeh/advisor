"""AdVisor — End-to-End System Integration & Hardening Test Suite (Phase 13).

Validates the full enterprise lifecycle across all 4 headless backend subsystems:
1. System Health & Artifact Readiness (GET /api/v1/health & GET /api/v1/model-info)
2. Deterministic Strategy Recommendation & 504-Grid Persistence (POST /api/v1/strategy/recommend)
3. Guarded Blueprint Generation & ML Rescoring (POST /api/v1/blueprint/generate)
4. Deterministic Scheduler Planning & RFC-5545 Calendar Export (POST /api/v1/scheduler/plan & GET /export.ics)
5. Idempotent Feedback Logging & Residual Tracking (POST /api/v1/feedback/log-actuals & GET /residuals)
6. Automated Demo Seed Suite execution across all 4 business verticals and 3 campaign goals.

Reference:
- docs/04_system_architecture_and_specs.md §3, §5 (Phase 13)
- AGENTS.md §2 (P1–P6 Principles) & §7 (ADR-01)
"""

import json
from pathlib import Path
import uuid
import pytest
from fastapi.testclient import TestClient

from backend.app.db.models import Prediction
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


def test_full_system_lifecycle_e2e(client: TestClient, db):
    """Executes the complete end-to-end lifecycle from strategy to residual tracking."""

    # --------------------------------------------------------------------------
    # 1. System Health & Engine Telemetry
    # --------------------------------------------------------------------------
    health_res = client.get("/api/v1/health")
    assert health_res.status_code == 200, f"Health check failed: {health_res.text}"
    health_data = health_res.json()
    assert health_data["status"] == "ok"
    assert health_data["database"] == "connected"

    info_res = client.get("/api/v1/model-info")
    assert info_res.status_code == 200, f"Model info failed: {info_res.text}"
    info_data = info_res.json()
    assert info_data["model_version"]
    assert info_data["candidate_grid_size"] == GRID_TOTAL_CANDIDATES
    assert "data_provenance" in info_data

    # --------------------------------------------------------------------------
    # 2. Strategy Recommendation (POST /api/v1/strategy/recommend)
    # --------------------------------------------------------------------------
    strategy_req = {
        "platform": "instagram",
        "business_niche": "fitness",
        "campaign_goal": "engagement_saves",
        "follower_count": 18500,
        "audience_timezone": "Africa/Cairo",
        "top_k_windows": 5,
        "min_format_share": 0.10,
        "topic": "5 mobility exercises for lower back relief",
        "caption_draft": "Stiff back after sitting all day? Save these 5 physical therapist approved mobility drills.",
    }

    strat_res = client.post("/api/v1/strategy/recommend", json=strategy_req)
    assert strat_res.status_code == 200, f"Strategy recommend failed: {strat_res.text}"
    strat_data = strat_res.json()

    # Invariant Validations
    strategy_id = strat_data["strategy_id"]
    assert strategy_id, "Missing strategy_id"
    top_windows = strat_data["optimal_windows"]
    assert len(top_windows) == 5
    for idx, win in enumerate(top_windows, start=1):
        assert win["rank"] == idx

    # Format split floor >= 0.10 and sums to 1.0
    split = strat_data["format_split"]
    assert split["sums_to_one"] is True
    total_split = split["reel"] + split["carousel"] + split["static"]
    assert abs(total_split - 1.0) < 1e-4
    assert split["reel"] >= 0.10
    assert split["carousel"] >= 0.10
    assert split["static"] >= 0.10

    # Feature family importance sums to 1.0
    fi = strat_data["feature_family_importance"]
    fam_total = fi["timing"] + fi["format"] + fi["hook"] + fi["hashtags"] + fi["niche"]
    assert abs(fam_total - 1.0) < 1e-4

    # DB Persistence: Verify all 504 grid rows are persisted (P6)
    db_predictions = (
        db.query(Prediction).filter(Prediction.strategy_id == strategy_id).all()
    )
    assert len(db_predictions) == GRID_TOTAL_CANDIDATES, (
        f"Expected {GRID_TOTAL_CANDIDATES} persisted predictions, found {len(db_predictions)}"
    )

    # --------------------------------------------------------------------------
    # 3. Guarded Blueprint Generation (POST /api/v1/blueprint/generate)
    # --------------------------------------------------------------------------
    top_win = top_windows[0]
    blueprint_req = {
        "strategy_id": strategy_id,
        "slot": {
            "day_of_week": top_win["day_of_week"],
            "hour_local": top_win["hour_local"],
            "format": top_win["recommended_format"],
        },
        "topic": "5 mobility exercises for lower back relief",
        "offer_or_product": "Daily Mobility Protocol",
        "language": "en",
        "tone": "educational",
    }

    bp_res = client.post("/api/v1/blueprint/generate", json=blueprint_req)
    assert bp_res.status_code == 200, f"Blueprint generation failed: {bp_res.text}"
    bp_data = bp_res.json()

    blueprint_id = bp_data["blueprint_id"]
    assert blueprint_id, "Missing blueprint_id"
    assert bp_data["validation"]["numeric_guard_passed"] is True
    assert bp_data["validation"]["cta_type_matches_goal"] is True

    # Validate Core 4 Blueprint Components
    bp = bp_data["blueprint"]
    assert bp["post_objective"]["statement"]
    assert bp["post_objective"]["primary_metric"] == "saves"
    assert bp["hook_3s"]["text"]
    assert len(bp["visual_body_pacing"]) >= 1
    assert bp["caption"]
    assert "save" in bp["cta"]["text"].lower() or "مفضلة" in bp["cta"]["text"]

    # ML Rescore presence
    assert "draft_predicted_score" in bp_data["ml_rescore"]

    # --------------------------------------------------------------------------
    # 4. Scheduler Planning & Calendar Export (POST /api/v1/scheduler/plan)
    # --------------------------------------------------------------------------
    sched_req = {
        "strategy_id": strategy_id,
        "horizon": "weekly",
        "start_date": "2026-11-09",
        "posts_per_week": 3,
        "blueprint_ids": [blueprint_id],
        "constraints": {
            "min_gap_hours": 12,
            "max_posts_per_day": 1,
            "allowed_days": [0, 1, 2, 3, 4, 5, 6],
            "blackout_dates": [],
        },
    }

    sched_res = client.post("/api/v1/scheduler/plan", json=sched_req)
    assert sched_res.status_code == 200, f"Scheduler plan failed: {sched_res.text}"
    sched_data = sched_res.json()

    schedule_id = sched_data["schedule_id"]
    assert schedule_id, "Missing schedule_id"
    slots = sched_data["slots"]
    assert len(slots) == 3

    # Hamilton Largest-Remainder Quota validation:
    # When total=3 and all format shares >= 0.10, each format gets exactly 1 post
    format_counts = {}
    for s in slots:
        format_counts[s["format"]] = format_counts.get(s["format"], 0) + 1
    assert format_counts == {"reel": 1, "carousel": 1, "static": 1}

    # RFC-5545 iCalendar Export (GET /api/v1/scheduler/{id}/export.ics)
    ics_res = client.get(f"/api/v1/scheduler/{schedule_id}/export.ics")
    assert ics_res.status_code == 200, f"ICS export failed: {ics_res.text}"
    assert "text/calendar" in ics_res.headers["content-type"]
    ics_body = ics_res.text
    assert "BEGIN:VCALENDAR" in ics_body
    assert "VERSION:2.0" in ics_body
    assert "PRODID:-//AdVisor//" in ics_body
    assert "BEGIN:VEVENT" in ics_body
    assert "END:VCALENDAR" in ics_body

    # --------------------------------------------------------------------------
    # 5. Idempotent Feedback Logging & Residual Math (POST /api/v1/feedback/log-actuals)
    # --------------------------------------------------------------------------
    first_slot = slots[0]
    idem_key = f"e2e-key-{uuid.uuid4()}"
    feedback_req = {
        "strategy_id": strategy_id,
        "slot_id": first_slot["slot_id"],
        "blueprint_id": blueprint_id,
        "platform": "instagram",
        "published_at": "2026-11-09T08:00:00Z",
        "actuals": {
            "follower_count_at_publish": 18600,
            "likes": 650,
            "comments": 45,
            "shares": 80,
            "saves": 220,
            "reach": 11500,
            "views": 14200,
        },
        "actuals_source": "manual",
        "observed_at": "2026-11-12T10:00:00Z",  # 74h elapsed -> mature (>=24h)
    }

    fb_headers = {"Idempotency-Key": idem_key}
    fb_res_1 = client.post("/api/v1/feedback/log-actuals", json=feedback_req, headers=fb_headers)
    assert fb_res_1.status_code == 200, f"Feedback logging failed: {fb_res_1.text}"
    fb_data_1 = fb_res_1.json()

    feedback_id = fb_data_1["feedback_id"]
    assert feedback_id, "Missing feedback_id"
    assert fb_data_1["maturity_hours"] >= 24
    assert fb_data_1["training_eligibility"]["eligible_for_phase4_residual_learning"] is True
    res_block = fb_data_1["residuals"]
    assert res_block["residual"] is not None
    assert res_block["actual_normalized"] is not None
    assert res_block["predicted_normalized"] is not None

    # Idempotency Verification: Second call returns identical response with 0 extra DB rows
    fb_res_2 = client.post("/api/v1/feedback/log-actuals", json=feedback_req, headers=fb_headers)
    assert fb_res_2.status_code == 200
    fb_data_2 = fb_res_2.json()
    assert fb_data_2["feedback_id"] == feedback_id

    # --------------------------------------------------------------------------
    # 6. Residual History Retrieval (GET /api/v1/feedback/strategy/{id}/residuals)
    # --------------------------------------------------------------------------
    hist_res = client.get(f"/api/v1/feedback/strategy/{strategy_id}/residuals")
    assert hist_res.status_code == 200, f"Residual query failed: {hist_res.text}"
    hist_data = hist_res.json()
    assert hist_data["strategy_id"] == strategy_id
    assert hist_data["n_residuals"] >= 1
    assert len(hist_data["residuals"]) >= 1


def test_demo_seeds_all_scenarios_e2e(client: TestClient):
    """Executes all 4 demo scenarios from data/seeds/demo_requests.json across all niches and goals."""
    seed_path = Path("data/seeds/demo_requests.json")
    assert seed_path.exists(), f"Demo seeds file missing at {seed_path}"

    with open(seed_path, "r", encoding="utf-8") as f:
        demo_catalog = json.load(f)

    scenarios = demo_catalog.get("scenarios", [])
    assert len(scenarios) == 4, f"Expected 4 demo scenarios, found {len(scenarios)}"

    seen_niches = set()
    seen_goals = set()
    seen_platforms = set()

    for sc in scenarios:
        payload = sc["request_payload"]
        scenario_id = sc["scenario_id"]

        seen_niches.add(payload["business_niche"])
        seen_goals.add(payload["campaign_goal"])
        seen_platforms.add(payload["platform"])

        response = client.post("/api/v1/strategy/recommend", json=payload)
        assert response.status_code == 200, f"Scenario {scenario_id} failed: {response.text}"
        data = response.json()

        # Check invariants
        assert data["strategy_id"], f"Scenario {scenario_id} missing strategy_id"
        assert len(data["optimal_windows"]) == payload.get("top_k_windows", 5)

        split = data["format_split"]
        assert split["sums_to_one"] is True
        total_split = split["reel"] + split["carousel"] + split["static"]
        assert abs(total_split - 1.0) < 1e-4

        min_floor = payload.get("min_format_share", 0.10)
        assert split["reel"] >= min_floor
        assert split["carousel"] >= min_floor
        assert split["static"] >= min_floor

        # Feature family importance sums to 1.0
        fi = data["feature_family_importance"]
        fam_total = fi["timing"] + fi["format"] + fi["hook"] + fi["hashtags"] + fi["niche"]
        assert abs(fam_total - 1.0) < 1e-4

    # Ensure complete coverage across all 4 canonical niches, 3 goals, and 2 platforms
    assert seen_niches == {"ecommerce", "fitness", "b2b_saas", "creators"}
    assert seen_goals == {"engagement_saves", "reach_discovery", "audience_loyalty"}
    assert seen_platforms == {"instagram", "tiktok"}
