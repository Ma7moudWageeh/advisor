"""AdVisor Backend — Blueprint Generation API & Validation Guard Tests.

Enforces:
- P1: Code Calculates, AI Explains via numeric_guard.
- Rejection of hallucinated stats and percentages.
- Retries (up to 2) and fallback template triggering on exhaustion.
- Goal-to-CTA contract (engagement_saves -> save, audience_loyalty -> share/comment).
- Format-specific visual pacing (Reel 15-45s duration sum, Carousel 5-10 slides, Static 1 image).
- Deterministic ML rescoring presence.
"""

from typing import Any, Dict
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services.llm.client import DefaultLLMClient


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="module")
def sample_strategy_id(client: TestClient) -> str:
    """Helper to create a parent strategy in the test database."""
    res = client.post(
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
    assert res.status_code == 200
    return res.json()["strategy_id"]


def test_generate_blueprint_success_english_reel(client: TestClient, sample_strategy_id: str):
    """Generates valid English Reel blueprint with mock LLM passing all guards."""
    mock_payload = {
        "post_objective": {
            "statement": "Teach beginners the core fundamentals of lower back strengthening.",
            "primary_metric": "saves",
        },
        "hook_3s": {
            "text": "3 exercises to strengthen your lower back safely",
            "char_count": 48,
            "word_count": 7,
            "features": {"hook_has_number": 1, "hook_has_question": 0, "hook_has_exclamation": 0},
            "badge": "3-second hook",
        },
        "visual_body_pacing": [
            {
                "index": 1,
                "kind": "scene",
                "label": "Hook",
                "on_screen_text": "3 lower back exercises",
                "visual_direction": "Direct to camera with bold header.",
                "duration_s": 5.0,
            },
            {
                "index": 2,
                "kind": "scene",
                "label": "Exercise 1",
                "on_screen_text": "Bird Dog for core stability",
                "visual_direction": "Demonstrating proper form on a mat.",
                "duration_s": 8.0,
            },
            {
                "index": 3,
                "kind": "scene",
                "label": "Exercise 2",
                "on_screen_text": "Glute Bridges with pause",
                "visual_direction": "Side profile view with pelvic tilt cues.",
                "duration_s": 8.0,
            },
            {
                "index": 4,
                "kind": "scene",
                "label": "CTA",
                "on_screen_text": "Save this routine for your next gym session",
                "visual_direction": "End screen pointing to bookmark button.",
                "duration_s": 4.0,
            },
        ],
        "cta": {
            "type": "save",
            "text": "Save this routine for your next gym session.",
            "placement": "final_scene_and_caption",
        },
        "caption": (
            "Building lower back strength requires consistency and proper mechanics. "
            "Incorporate these 3 foundational exercises into your weekly routine to protect your spine. "
            "Save this post to follow along during your workout!"
        ),
        "hashtags": ["#lowerback", "#mobility", "#fitnesstips"],
    }

    # Inject mock handler
    DefaultLLMClient.set_mock_handler(lambda prompt, sys: mock_payload)

    request_data = {
        "strategy_id": sample_strategy_id,
        "slot": {"day_of_week": 1, "hour_local": 18, "format": "reel"},
        "topic": "3 lower back exercises for desk workers",
        "language": "en",
        "tone": "educational",
    }

    response = client.post("/api/v1/blueprint/generate", json=request_data)
    assert response.status_code == 200

    data = response.json()
    assert "blueprint_id" in data
    assert data["strategy_id"] == sample_strategy_id
    assert data["format"] == "reel"
    assert data["goal"] == "engagement_saves"

    # Blueprint content
    bp = data["blueprint"]
    assert bp["hook_3s"]["text"] == "3 exercises to strengthen your lower back safely"
    assert len(bp["visual_body_pacing"]) == 4

    # Duration sum in [15, 45]
    total_dur = sum(s["duration_s"] for s in bp["visual_body_pacing"])
    assert 15.0 <= total_dur <= 45.0

    # Validation guards
    val = data["validation"]
    assert val["numeric_guard_passed"] is True
    assert val["cta_type_matches_goal"] is True
    assert val["attempts"] == 1
    assert val["used_fallback_template"] is False

    # ML Rescore
    rescore = data["ml_rescore"]
    assert "draft_predicted_score" in rescore
    assert "baseline_predicted_score" in rescore
    assert isinstance(rescore["beats_baseline"], bool)

    # Clean up mock
    DefaultLLMClient.set_mock_handler(None)


def test_generate_blueprint_success_arabic_carousel(client: TestClient, sample_strategy_id: str):
    """Generates valid Arabic Carousel blueprint with 5 slides."""
    mock_payload_ar = {
        "post_objective": {
            "statement": "تقديم نصائح لتغذية لاعبي كمال الأجسام المبتدئين ليحفظوه كمرجع.",
            "primary_metric": "saves",
        },
        "hook_3s": {
            "text": "5 أخطاء شائعة في التغذية يقع فيها المبتدئون",
            "char_count": 41,
            "word_count": 7,
            "features": {"hook_has_number": 1, "hook_has_question": 0, "hook_has_exclamation": 0},
            "badge": "3-second hook",
        },
        "visual_body_pacing": [
            {
                "index": i,
                "kind": "slide",
                "label": f"شريحة {i}",
                "on_screen_text": f"نص الشريحة رقم {i}",
                "visual_direction": "تصميم بخلفية داكنة ونصوص واضحة.",
                "duration_s": None,
            }
            for i in range(1, 6)
        ],
        "cta": {
            "type": "save",
            "text": "احفظ هذا المنشور في المفضلة للرجوع إليه عند تحضير وجباتك.",
            "placement": "final_slide_and_caption",
        },
        "caption": "التغذية الصحيحة هي الأساس لتحقيق نتائج ملموسة. احفظ هذا المنشور المفيد لتستفيد منه دائماً.",
        "hashtags": ["#تغذية", "#كمال_اجسام", "#صحة"],
    }

    DefaultLLMClient.set_mock_handler(lambda prompt, sys: mock_payload_ar)

    request_data = {
        "strategy_id": sample_strategy_id,
        "slot": {"day_of_week": 3, "hour_local": 20, "format": "carousel"},
        "topic": "5 أخطاء شائعة في التغذية",
        "language": "ar",
        "tone": "educational",
    }

    response = client.post("/api/v1/blueprint/generate", json=request_data)
    assert response.status_code == 200

    data = response.json()
    assert data["format"] == "carousel"
    assert data["validation"]["numeric_guard_passed"] is True
    assert data["validation"]["used_fallback_template"] is False
    assert len(data["blueprint"]["visual_body_pacing"]) == 5
    for s in data["blueprint"]["visual_body_pacing"]:
        assert s["duration_s"] is None

    DefaultLLMClient.set_mock_handler(None)


def test_numeric_guard_rejects_hallucinated_stats_and_retries(client: TestClient, sample_strategy_id: str):
    """LLM hallucinating stats is rejected by numeric_guard and succeeds on retry."""
    call_count = 0

    def mock_generator(prompt: str, sys: str):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            # First attempt: contains forbidden percentage '+35% reach'
            return {
                "post_objective": {
                    "statement": "Increase your reach by +35% with this routine.",
                    "primary_metric": "saves",
                },
                "hook_3s": {
                    "text": "Get 50% more gains with this routine",
                    "char_count": 36,
                    "word_count": 7,
                    "features": {"hook_has_number": 1, "hook_has_question": 0, "hook_has_exclamation": 0},
                    "badge": "3-second hook",
                },
                "visual_body_pacing": [
                    {
                        "index": 1,
                        "kind": "image",
                        "label": "Focal",
                        "on_screen_text": "Static graphic",
                        "visual_direction": "Clean visual.",
                        "duration_s": None,
                    }
                ],
                "cta": {"type": "save", "text": "Save this post.", "placement": "caption"},
                "caption": "Boost your engagement by 20% today! Save this post.",
                "hashtags": ["#fitness"],
            }
        else:
            # Second attempt: clean output
            return {
                "post_objective": {
                    "statement": "Share practical advice on recovery habits.",
                    "primary_metric": "saves",
                },
                "hook_3s": {
                    "text": "The foundational recovery rule every athlete needs",
                    "char_count": 51,
                    "word_count": 7,
                    "features": {"hook_has_number": 0, "hook_has_question": 0, "hook_has_exclamation": 0},
                    "badge": "3-second hook",
                },
                "visual_body_pacing": [
                    {
                        "index": 1,
                        "kind": "image",
                        "label": "Focal",
                        "on_screen_text": "Recovery guide",
                        "visual_direction": "Clean visual.",
                        "duration_s": None,
                    }
                ],
                "cta": {"type": "save", "text": "Save this guide for later.", "placement": "caption"},
                "caption": "Proper recovery is essential for progress. Save this guide for your rest days.",
                "hashtags": ["#recovery"],
            }

    DefaultLLMClient.set_mock_handler(mock_generator)

    response = client.post(
        "/api/v1/blueprint/generate",
        json={
            "strategy_id": sample_strategy_id,
            "slot": {"day_of_week": 2, "hour_local": 14, "format": "static"},
            "topic": "Proper recovery habits for athletes",
            "language": "en",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["validation"]["attempts"] == 2
    assert data["validation"]["numeric_guard_passed"] is True
    assert data["validation"]["used_fallback_template"] is False

    DefaultLLMClient.set_mock_handler(None)


def test_retry_exhaustion_triggers_fallback(client: TestClient, sample_strategy_id: str):
    """When LLM continuously fails validation, deterministic fallback template triggers."""
    # Always return broken/hallucinating payload
    DefaultLLMClient.set_mock_handler(
        lambda p, s: {
            "post_objective": {"statement": "Guaranteed +85% reach viral trick", "primary_metric": "saves"},
            "hook_3s": {"text": "99% fail this test", "char_count": 18, "word_count": 4, "features": {"hook_has_number": 1, "hook_has_question": 0, "hook_has_exclamation": 0}, "badge": "3-second hook"},
            "visual_body_pacing": [],
            "cta": {"type": "save", "text": "Save it", "placement": "caption"},
            "caption": "Fake metric 100k views",
            "hashtags": [],
        }
    )

    response = client.post(
        "/api/v1/blueprint/generate",
        json={
            "strategy_id": sample_strategy_id,
            "slot": {"day_of_week": 4, "hour_local": 19, "format": "reel"},
            "topic": "Morning mobility routine",
            "language": "en",
        },
    )
    assert response.status_code == 200
    data = response.json()

    # Fallback template was activated
    assert data["validation"]["used_fallback_template"] is True
    assert data["validation"]["attempts"] == 3
    assert data["validation"]["numeric_guard_passed"] is True
    assert len(data["blueprint"]["visual_body_pacing"]) >= 3

    DefaultLLMClient.set_mock_handler(None)


def test_get_blueprint_endpoint(client: TestClient, sample_strategy_id: str):
    """GET /api/v1/blueprint/{id} retrieves saved blueprint from database."""
    DefaultLLMClient.set_mock_handler(None)  # Use fallback template

    create_res = client.post(
        "/api/v1/blueprint/generate",
        json={
            "strategy_id": sample_strategy_id,
            "slot": {"day_of_week": 0, "hour_local": 12, "format": "static"},
            "topic": "Hydration tips for runners",
        },
    )
    assert create_res.status_code == 200
    bp_id = create_res.json()["blueprint_id"]

    # Fetch blueprint by ID
    get_res = client.get(f"/api/v1/blueprint/{bp_id}")
    assert get_res.status_code == 200
    fetched = get_res.json()
    assert fetched["blueprint_id"] == bp_id
    assert fetched["strategy_id"] == sample_strategy_id
    assert fetched["topic"] == "Hydration tips for runners"
    assert "blueprint" in fetched
    assert "validation" in fetched

    # Non-existent ID returns 404
    res_404 = client.get("/api/v1/blueprint/non-existent-uuid")
    assert res_404.status_code == 404
