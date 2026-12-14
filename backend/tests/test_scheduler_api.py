"""AdVisor Backend — Scheduler API & Calendar Export Integration Tests.

Enforces:
- P1: Code Calculates, AI Explains (deterministic integer slot allocation).
- Largest-remainder format apportionment (Hamilton's method).
- Min-gap hours enforcement (consecutive slots >= min_gap_hours).
- Blackout dates and allowed days exclusion.
- Horizon handling (weekly = 7 days, monthly = 4 weeks / 28 days).
- RFC-5545 iCalendar (.ics) export compliance.
"""

from datetime import datetime
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services.scheduler_service import SchedulerService


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="module")
def sample_strategy_id(client: TestClient) -> str:
    """Helper creating parent strategy in test database."""
    res = client.post(
        "/api/v1/strategy/recommend",
        json={
            "platform": "instagram",
            "business_niche": "retail_ecommerce",
            "campaign_goal": "reach_discovery",
            "follower_count": 20000,
            "audience_timezone": "Africa/Cairo",
            "top_k_windows": 5,
            "min_format_share": 0.10,
        },
    )
    assert res.status_code == 200
    return res.json()["strategy_id"]


def test_largest_remainder_quotas_unit():
    """Validates Hamilton's method format apportionment across diverse totals."""
    split = {"reel": 0.22, "carousel": 0.61, "static": 0.17}

    # N = 5: Floor guarantee gives each >= 1
    q5 = SchedulerService.calculate_format_quotas(split, 5)
    assert sum(q5.values()) == 5
    assert q5["reel"] >= 1
    assert q5["carousel"] >= 1
    assert q5["static"] >= 1

    # N = 7
    q7 = SchedulerService.calculate_format_quotas(split, 7)
    assert sum(q7.values()) == 7
    assert q7["carousel"] > q7["reel"]
    assert q7["carousel"] > q7["static"]

    # N = 20 (monthly 4 weeks x 5 posts)
    q20 = SchedulerService.calculate_format_quotas(split, 20)
    assert sum(q20.values()) == 20
    assert q20["reel"] + q20["carousel"] + q20["static"] == 20


def test_plan_weekly_schedule_success(client: TestClient, sample_strategy_id: str):
    """POST /api/v1/scheduler/plan generates valid weekly schedule."""
    request_data = {
        "strategy_id": sample_strategy_id,
        "horizon": "weekly",
        "start_date": "2026-11-02",  # Monday
        "posts_per_week": 5,
        "constraints": {
            "min_gap_hours": 12,
            "max_posts_per_day": 1,
            "allowed_days": [0, 1, 2, 3, 4, 5, 6],
        },
    }

    response = client.post("/api/v1/scheduler/plan", json=request_data)
    assert response.status_code == 200

    data = response.json()
    assert "schedule_id" in data
    assert data["strategy_id"] == sample_strategy_id
    assert data["horizon"] == "weekly"
    assert data["timezone"] == "Africa/Cairo"

    slots = data["slots"]
    assert len(slots) == 5
    assert data["summary"]["total_slots"] == 5

    # Check publishing settings (MVP manual export only)
    pub = data["publishing"]
    assert pub["mode"] == "manual_export"
    assert pub["auto_publish_enabled"] is False

    # Check export url
    exp = data["export"]
    assert "ics_url" in exp
    assert exp["ics_url"] == f"/api/v1/scheduler/{data['schedule_id']}/export.ics"

    # Verify chronological ordering
    for i in range(len(slots) - 1):
        t1 = datetime.fromisoformat(slots[i]["scheduled_at_utc"].replace("Z", "+00:00"))
        t2 = datetime.fromisoformat(slots[i + 1]["scheduled_at_utc"].replace("Z", "+00:00"))
        assert t1 <= t2


def test_min_gap_hours_enforced(client: TestClient, sample_strategy_id: str):
    """Consecutive scheduled slots must strictly respect min_gap_hours."""
    response = client.post(
        "/api/v1/scheduler/plan",
        json={
            "strategy_id": sample_strategy_id,
            "horizon": "weekly",
            "start_date": "2026-11-02",
            "posts_per_week": 4,
            "constraints": {
                "min_gap_hours": 16,  # 16-hour gap
                "max_posts_per_day": 1,
            },
        },
    )
    assert response.status_code == 200
    slots = response.json()["slots"]
    assert len(slots) == 4

    for i in range(len(slots) - 1):
        t1 = datetime.fromisoformat(slots[i]["scheduled_at_utc"].replace("Z", "+00:00"))
        t2 = datetime.fromisoformat(slots[i + 1]["scheduled_at_utc"].replace("Z", "+00:00"))
        gap_hours = (t2 - t1).total_seconds() / 3600.0
        assert gap_hours >= 16.0, f"Slots {i} and {i+1} have gap {gap_hours} < 16h"


def test_blackout_dates_and_allowed_days(client: TestClient, sample_strategy_id: str):
    """Blackout dates and disallowed weekdays must be strictly excluded."""
    # Disallow Wednesday (day 2), blackout Friday 2026-11-06
    blackout_date = "2026-11-06"
    response = client.post(
        "/api/v1/scheduler/plan",
        json={
            "strategy_id": sample_strategy_id,
            "horizon": "weekly",
            "start_date": "2026-11-02",
            "posts_per_week": 4,
            "constraints": {
                "min_gap_hours": 8,
                "max_posts_per_day": 1,
                "blackout_dates": [blackout_date],
                "allowed_days": [0, 1, 3, 4],  # Mon, Tue, Thu, Fri (Wed & Weekends disallowed)
            },
        },
    )
    assert response.status_code == 200
    slots = response.json()["slots"]

    for slot in slots:
        local_iso = slot["scheduled_at_local"]
        slot_date = local_iso.split("T")[0]
        # Assert Friday 2026-11-06 was not scheduled
        assert slot_date != blackout_date
        # Assert day of week is in allowed_days
        assert slot["day_of_week"] in [0, 1, 3, 4]


def test_plan_monthly_schedule(client: TestClient, sample_strategy_id: str):
    """Monthly horizon plans 4 consecutive weeks (28 days)."""
    response = client.post(
        "/api/v1/scheduler/plan",
        json={
            "strategy_id": sample_strategy_id,
            "horizon": "monthly",
            "start_date": "2026-11-02",
            "posts_per_week": 5,
            "constraints": {
                "min_gap_hours": 12,
                "max_posts_per_day": 1,
            },
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["horizon"] == "monthly"
    slots = data["slots"]
    # 4 weeks x 5 posts/week = 20 slots
    assert len(slots) == 20
    assert data["summary"]["total_slots"] == 20


def test_ics_export_endpoint(client: TestClient, sample_strategy_id: str):
    """GET /api/v1/scheduler/{id}/export.ics returns valid RFC-5545 iCalendar payload."""
    plan_res = client.post(
        "/api/v1/scheduler/plan",
        json={
            "strategy_id": sample_strategy_id,
            "horizon": "weekly",
            "start_date": "2026-11-02",
            "posts_per_week": 3,
        },
    )
    assert plan_res.status_code == 200
    sched_id = plan_res.json()["schedule_id"]

    # Export calendar
    ics_res = client.get(f"/api/v1/scheduler/{sched_id}/export.ics")
    assert ics_res.status_code == 200
    assert "text/calendar" in ics_res.headers["content-type"]
    assert f"schedule_{sched_id}.ics" in ics_res.headers["content-disposition"]

    content = ics_res.text
    assert "BEGIN:VCALENDAR" in content
    assert "VERSION:2.0" in content
    assert "PRODID:-//AdVisor//Content Scheduler 1.0//EN" in content
    assert "BEGIN:VEVENT" in content
    assert content.count("BEGIN:VEVENT") == 3
    assert content.count("END:VEVENT") == 3
    assert "END:VCALENDAR" in content


def test_get_schedule_endpoint(client: TestClient, sample_strategy_id: str):
    """GET /api/v1/scheduler/{id} retrieves schedule with all associated slots."""
    plan_res = client.post(
        "/api/v1/scheduler/plan",
        json={
            "strategy_id": sample_strategy_id,
            "horizon": "weekly",
            "start_date": "2026-11-02",
            "posts_per_week": 3,
        },
    )
    assert plan_res.status_code == 200
    sched_id = plan_res.json()["schedule_id"]

    get_res = client.get(f"/api/v1/scheduler/{sched_id}")
    assert get_res.status_code == 200
    data = get_res.json()
    assert data["schedule_id"] == sched_id
    assert data["strategy_id"] == sample_strategy_id
    assert len(data["slots"]) == 3

    # Non-existent ID returns 404
    res_404 = client.get("/api/v1/scheduler/non-existent-uuid")
    assert res_404.status_code == 404
