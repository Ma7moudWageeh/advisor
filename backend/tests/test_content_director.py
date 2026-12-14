"""AdVisor Backend — AI Content Director & Interactive Calendar Tests.

Uses mocked httpx transports (zero live network calls) to verify:
1. Weekly content plan generation from LightGBM strategy output (mocked Groq JSON & fallback).
2. Duplicate detection, format fidelity (`static` != Carousel/Reel), raw-brief anti-echo guard,
   and targeted Groq repair retry loop.
3. Distinct weekly time slots even when raw ML top windows cluster on the same hour.
4. Fetching latest content plan via GET /api/v1/content-plan/latest.
5. Inline editing via PATCH /api/v1/content-plan/posts/{post_id}.
6. Single-post regeneration via POST /api/v1/content-plan/posts/{post_id}/regenerate
   without mutating sibling posts.
7. Calendar commitment (POST /api/v1/calendar/schedule), cross-posting (`both`),
   and retrieval via GET /api/v1/calendar/posts & GET /api/v1/automation/queue.
"""

import json
import httpx
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services.llm_client import OpenAICompatibleLLMClient, get_llm_client


SAMPLE_STRATEGY_PAYLOAD = {
    "strategy_id": "test-strategy-director-001",
    "platform": "instagram",
    "business_niche": "ecommerce",
    "campaign_goal": "engagement_saves",
    "audience_timezone": "Africa/Cairo",
    "brand_brief": "Minimalist linen summer capsule collection with eco-friendly packaging",
    "language": "en",
    "num_posts": 6,
    "format_split": {"reel": 0.50, "carousel": 0.35, "static": 0.15},
    "feature_importance_families": {
        "timing": 0.36,
        "format": 0.28,
        "hook": 0.19,
        "niche": 0.11,
        "hashtags": 0.06,
    },
    "hook_rules": [
        {
            "rule_id": "rule_num",
            "recommendation_text": "Open with a concrete number to maximize saves.",
        }
    ],
    "top_windows": [
        {
            "rank": 1,
            "day_of_week": 3,
            "hour_local": 20,
            "format": "reel",
            "confidence_score": 0.86,
            "lift_vs_grid_mean_pct": 34.2,
        },
        {
            "rank": 2,
            "day_of_week": 6,
            "hour_local": 19,
            "format": "carousel",
            "confidence_score": 0.81,
            "lift_vs_grid_mean_pct": 28.5,
        },
        {
            "rank": 3,
            "day_of_week": 1,
            "hour_local": 21,
            "format": "reel",
            "confidence_score": 0.77,
            "lift_vs_grid_mean_pct": 22.1,
        },
    ],
}


def _build_format_faithful_body(fmt: str, idx: int) -> str:
    reel_scripts = [
        "Scene 1 (0-3s): Founder introduces breathable cotton-linen tailoring directly on camera.\nScene 2 (3-12s): Show natural sunlight airflow through the weave.\nScene 3 (12-22s): End frame pointing to bookmark.",
        "Scene 1 (0-3s): Suitcase zip-up showing wrinkle-free rolling fold for coastal flights.\nScene 2 (3-14s): Compare bulky luggage against 4 versatile pieces.\nScene 3 (14-24s): Save reminder before packing.",
        "Scene 1 (0-3s): Close-up of wooden steamer relaxing collar creases in five seconds.\nScene 2 (3-12s): Warn against scorching hot dry irons on organic yarn.\nScene 3 (12-22s): Bookmark this garment care hack.",
        "Scene 1 (0-3s): Rapid cut comparing ivory, sand, and olive outfits at golden hour.\nScene 2 (3-12s): Ask followers which shade fits their wardrobe best.\nScene 3 (12-20s): Point to comments for voting.",
        "Scene 1 (0-3s): Morning coffee transition from office desk to rooftop dinner in one overshirt.\nScene 2 (3-13s): Swap loafers for sneakers with quick snap cut.\nScene 3 (13-21s): Invite viewers to share their go-to summer piece.",
        "Scene 1 (0-3s): Unboxing recyclable kraft wrap and hand-stamped thank you card.\nScene 2 (3-11s): Show plastic-free garment pouch reuse.\nScene 3 (11-20s): Prompt viewers to message for gift orders.",
        "Scene 1 (0-3s): Tailor chalking clean shoulder line on raw flax fabric.\nScene 2 (3-14s): Explain why small-batch cutting eliminates waste.\nScene 3 (14-22s): Follow for weekly studio dispatches.",
    ]
    carousel_scripts = [
        "Slide 1 (Cover): Artisan stitching inspection inside our Cairo workshop.\nSlide 2: Sourcing certified organic flax yarn.\nSlide 3: Double-reinforced seams built for daily wear.\nSlide 4 (CTA): Save this behind-the-scenes guide.",
        "Slide 1 (Cover): Effortless sizing and direct DM ordering walkthrough.\nSlide 2: Measure chest and shoulder width in 30 seconds.\nSlide 3: Next-day doorstep delivery across Egypt.\nSlide 4 (CTA): Bookmark before placing your order.",
        "Slide 1 (Cover): 5 timeless neutral combinations for warm evenings.\nSlide 2: Pair sand trousers with crisp white shirt.\nSlide 3: Layer olive overshirt for breezy nights.\nSlide 4 (CTA): Save for weekend styling.",
        "Slide 1 (Cover): 4 fabric myths that ruin summer comfort.\nSlide 2: Why heavy synthetics trap midday heat.\nSlide 3: Breathable weave breathability breakdown.\nSlide 4 (CTA): Share with a friend shopping for summer.",
        "Slide 1 (Cover): Inside our zero-plastic eco packaging promise.\nSlide 2: Compostable tissue paper and soy ink.\nSlide 3: Reusable cotton travel drawstring bag.\nSlide 4 (CTA): Tell us what sustainability detail matters most.",
        "Slide 1 (Cover): Capsule wardrobe math — 6 pieces, 14 distinct outfits.\nSlide 2: Mix tailored shorts with relaxed camp collar.\nSlide 3: Dress up neutral trousers with leather belt.\nSlide 4 (CTA): Save this formula for travel season.",
        "Slide 1 (Cover): First-time buyer FAQ answered honestly.\nSlide 2: Free 14-day size exchange policy.\nSlide 3: Cash on delivery and card checkout options.\nSlide 4 (CTA): DM us your height for instant fit advice.",
    ]
    static_scripts = [
        "Visual Concept: Minimalist flat-lay photograph of folded neutral linen shirts on travertine stone.\nMain Headline on Image: 'Built for Warm Cairo Evenings'\nLayout Note: Clean editorial typography with generous whitespace.",
        "Visual Concept: Crisp 3-row visual care checklist card on soft ivory background.\nMain Headline on Image: 'Keep Organic Linen Looking New'\nLayout Note: Balanced margins and high contrast for instant mobile readability.",
        "Visual Concept: Macro studio portrait of woven natural flax fibers bathed in morning shadow.\nMain Headline on Image: 'Zero Synthetics, Pure Airflow'\nLayout Note: Minimal lower-third caption badge.",
        "Visual Concept: Clean comparison graphic contrasting breathable linen weave versus polyester.\nMain Headline on Image: 'Feel the 4-Degree Difference'\nLayout Note: Two-column grid with soft neutral divider.",
        "Visual Concept: Overhead studio shot of recyclable parcel box tied with raw twine.\nMain Headline on Image: 'Packed Without Single-Use Plastic'\nLayout Note: Centered serif headline above top fold.",
        "Visual Concept: Editorial lookbook frame featuring sand overshirt against limestone wall.\nMain Headline on Image: 'The Only Summer Layer You Need'\nLayout Note: Subtle bottom-corner brand monogram.",
        "Visual Concept: Clean typography quote poster celebrating slow small-batch craftsmanship.\nMain Headline on Image: 'Buy Fewer Pieces, Wear Them Longer'\nLayout Note: Wide breathing room with crisp dark slate lettering.",
    ]
    if fmt == "reel":
        return reel_scripts[idx % len(reel_scripts)]
    if fmt == "carousel":
        return carousel_scripts[idx % len(carousel_scripts)]
    return static_scripts[idx % len(static_scripts)]


def _make_mock_groq_plan_client() -> OpenAICompatibleLLMClient:
    """Returns an LLM client simulating a clean, format-faithful 6-post Groq JSON response."""
    unique_angles = [
        ("Welcome to our breathable summer studio", "Introduce our minimalist philosophy"),
        ("3 ways to pack light for coastal weekends", "Deliver a quick packing win"),
        ("Inside our fabric workshop: how we test seams", "Build behind-the-scenes trust"),
        ("Stop ironing linen wrong — try this steam trick", "Correct a common garment care mistake"),
        ("Which neutral palette fits your closet: sand or ivory?", "Spark community comments"),
        ("Ready for your capsule upgrade? Here is how to order", "Share a soft offer next step"),
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        assert body.get("response_format") == {"type": "json_object"}
        assert body.get("max_tokens", 0) >= 4096

        # Parse requested slots directly from user message so each post matches its exact format
        user_msg = body["messages"][-1]["content"]
        json_start = user_msg.find("{")
        prompt_data = json.loads(user_msg[json_start:])
        scheduled = prompt_data.get("scheduled_slots", [])

        posts = []
        for s in scheduled:
            idx = s["slot_index"]
            hook, obj = unique_angles[(idx - 1) % len(unique_angles)]
            posts.append(
                {
                    "slot_index": idx,
                    "objective": obj,
                    "hook_3s": hook,
                    "visual_body": _build_format_faithful_body(s["format"], idx),
                    "cta": f"Save post #{idx} to revisit when building your summer wardrobe.",
                    "caption": f"Unique editorial caption for angle #{idx}: {obj}.",
                    "hashtags": [f"#angle{idx}", "#summerlinen", "#capsulewardrobe", "#ecommerce"],
                }
            )
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-groq-mock-plan",
                "model": "openai/gpt-oss-120b",
                "choices": [
                    {
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "content": json.dumps({"posts": posts}),
                        },
                        "finish_reason": "stop",
                    }
                ],
            },
        )

    return OpenAICompatibleLLMClient(
        enabled=True,
        base_url="https://api.groq.com/openai/v1",
        api_key="mock-groq-key",
        model="openai/gpt-oss-120b",
        transport=httpx.MockTransport(handler),
    )


def _make_mock_groq_regen_client(captured_instructions: list) -> OpenAICompatibleLLMClient:
    """Returns an LLM client simulating single-post Groq rewrite respecting format."""

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        user_content = body["messages"][-1]["content"]
        captured_instructions.append(user_content)
        prompt_data = json.loads(user_content)
        fmt = prompt_data.get("format", "reel")
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-groq-mock-regen",
                "model": "openai/gpt-oss-120b",
                "choices": [
                    {
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "content": json.dumps(
                                {
                                    "objective": "Punchier save-driven hook test for summer linen",
                                    "hook_3s": "Stop sweating in heavy shirts: try this 3-piece linen hack",
                                    "visual_body": _build_format_faithful_body(fmt, 99),
                                    "cta": "Save this styling hack for your weekend wardrobe.",
                                    "caption": "Refreshed punchy copy built for maximum bookmark intent.",
                                    "hashtags": ["#linenhack", "#summerstyle", "#saved"],
                                }
                            ),
                        },
                        "finish_reason": "stop",
                    }
                ],
            },
        )

    return OpenAICompatibleLLMClient(
        enabled=True,
        base_url="https://api.groq.com/openai/v1",
        api_key="mock-groq-key",
        model="openai/gpt-oss-120b",
        transport=httpx.MockTransport(handler),
    )


def test_generate_weekly_plan_with_mocked_groq_and_fetch_latest():
    """Generates a 6-post weekly plan using mocked Groq JSON and retrieves it via /latest."""
    app.dependency_overrides[get_llm_client] = _make_mock_groq_plan_client
    try:
        with TestClient(app) as client:
            res = client.post("/api/v1/content-plan/generate", json=SAMPLE_STRATEGY_PAYLOAD)
            assert res.status_code == 200, res.text
            data = res.json()

            assert data["plan_id"]
            assert data["strategy_id"] == "test-strategy-director-001"
            assert data["generation_source"] == "groq"
            assert data["llm_model"] == "openai/gpt-oss-120b"
            assert len(data["posts"]) == 6

            fmt_counts = {}
            hooks = []
            for p in data["posts"]:
                fmt_counts[p["format"]] = fmt_counts.get(p["format"], 0) + 1
                hooks.append(p["hook_3s"])
                assert p["objective"]
                assert p["hook_3s"]
                assert p["visual_body"]
                assert p["cta"]
                assert p["caption"]
                assert len(p["hashtags"]) >= 1
                assert p["status"] == "draft"
                assert 0.0 <= p["ml_confidence_score"] <= 1.0
                assert "LightGBM" in p["rationale"]
                if p["format"] == "static":
                    assert "Slide 1" not in p["visual_body"]
                    assert "Scene 1" not in p["visual_body"]

            assert fmt_counts == {"reel": 3, "carousel": 2, "static": 1}
            assert len(set(hooks)) == 6

            latest_res = client.get("/api/v1/content-plan/latest")
            assert latest_res.status_code == 200
            latest = latest_res.json()
            assert latest["plan_id"] == data["plan_id"]
            assert len(latest["posts"]) == 6
    finally:
        app.dependency_overrides.clear()


def test_generate_weekly_plan_offline_fallback_arabic_unique_and_clean():
    """When LLM_ENABLED=false, fallback generates distinct Arabic posts without pasting raw brief verbatim."""
    offline_client = OpenAICompatibleLLMClient(enabled=False, base_url="", api_key="")
    app.dependency_overrides[get_llm_client] = lambda: offline_client
    try:
        with TestClient(app) as client:
            raw_brief = "البيدج لسه جديدة ونزل عليها زي الهوية فقط وعاوز بقا اشغل الشغل"
            ar_payload = {
                **SAMPLE_STRATEGY_PAYLOAD,
                "language": "ar",
                "num_posts": 6,
                "brand_brief": raw_brief,
                # Simulate all top_windows clustering on 12:00 to verify hour diversity
                "top_windows": [
                    {"rank": i + 1, "day_of_week": i, "hour_local": 12, "format": "static", "confidence_score": 0.7}
                    for i in range(6)
                ],
            }
            res = client.post("/api/v1/content-plan/generate", json=ar_payload)
            assert res.status_code == 200, res.text
            data = res.json()

            assert data["generation_source"] == "fallback"
            assert data["language"] == "ar"
            assert len(data["posts"]) == 6

            hooks = [p["hook_3s"] for p in data["posts"]]
            times = {p["time_slot"] for p in data["posts"]}
            assert len(set(hooks)) == 6, "Fallback must produce 6 distinct hooks"
            assert len(times) >= 5, f"Time slots should diversify across week, got {times}"

            for p in data["posts"]:
                assert raw_brief not in p["hook_3s"], "Fallback must NEVER paste raw strategic brief verbatim"
                if p["format"] == "static":
                    assert "شريحة 1" not in p["visual_body"]
                    assert "الشريحة 1" not in p["visual_body"]
                    assert "Slide 1" not in p["visual_body"]
                    assert "المشهد 1" not in p["visual_body"]
    finally:
        app.dependency_overrides.clear()


def test_duplicate_format_mismatch_and_brief_echo_trigger_targeted_repair():
    """Defective Groq outputs (duplicate hooks, Slide 1 in static, raw brief copy-paste, missing slots) trigger targeted repair."""
    raw_brief = "البيدج لسه جديدة ونزل عليها زي الهوية فقط وعاوز بقا اشغل الشغل"
    call_log = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        user_msg = body["messages"][-1]["content"]
        call_log.append(user_msg)

        if len(call_log) == 1:
            # Initial call: slot 1 valid, slot 2 duplicates slot 1, slot 3 copies raw brief,
            # slot 4 puts Carousel 'شريحة 1' inside whatever format, slots 5 & 6 missing!
            json_start = user_msg.find("{")
            prompt_data = json.loads(user_msg[json_start:])
            slots = prompt_data["scheduled_slots"]
            static_slot = next(s for s in slots if s["format"] == "static")
            s1 = slots[0]
            s2 = next(s for s in slots if s["slot_index"] not in (s1["slot_index"], static_slot["slot_index"]))

            defective_posts = [
                {
                    "slot_index": s1["slot_index"],
                    "objective": "تعريف الجمهور بهوية الصفحة وانطلاقتها",
                    "hook_3s": "أهلاً بكم! هنا تبدأ رحلتنا الحقيقية في عالم المنتجات الذكية",
                    "visual_body": _build_format_faithful_body(s1["format"], 1),
                    "cta": "احفظ المنشور وتابعنا للخطوات القادمة.",
                    "caption": "بداية قوية ومحتوى عملي من أول يوم.",
                    "hashtags": ["#انطلاقة", "#تسويق"],
                },
                {
                    # Duplicate of s1!
                    "slot_index": s2["slot_index"],
                    "objective": "مكرر",
                    "hook_3s": "أهلاً بكم! هنا تبدأ رحلتنا الحقيقية في عالم المنتجات الذكية",
                    "visual_body": _build_format_faithful_body(s2["format"], 1),
                    "cta": "احفظ المنشور.",
                    "caption": "مكرر.",
                    "hashtags": ["#مكرر"],
                },
                {
                    # Static format violation + verbatim brief echo!
                    "slot_index": static_slot["slot_index"],
                    "objective": "بوست ثابت خاطئ",
                    "hook_3s": f"3 خطوات مع {raw_brief}",
                    "visual_body": "شريحة 1 (الغلاف): هذا نص كاروسيل داخل بوست ثابت!",
                    "cta": "احفظ.",
                    "caption": "تجربة.",
                    "hashtags": ["#خطأ"],
                },
            ]
            return httpx.Response(
                200,
                json={
                    "id": "chatcmpl-call-1",
                    "model": "openai/gpt-oss-120b",
                    "choices": [{"index": 0, "message": {"role": "assistant", "content": json.dumps({"posts": defective_posts})}, "finish_reason": "stop"}],
                },
            )

        # Call #2: targeted repair — assert DO NOT REPEAT list is passed and return clean unique posts
        repair_data = json.loads(user_msg)
        assert len(repair_data["already_accepted_hooks_DO_NOT_REPEAT"]) == 1
        repaired_posts = []
        distinct_ar_hooks = [
            "3 نصائح سريعة تختصر عليك الوقت من أول تجربة",
            "نظرة داخل كواليس اختيار الخامات وجودة التغليف",
            "أكبر خطأ يقع فيه العملاء عند الشراء أونلاين",
            "شاركنا رأيك: أي منتج تحب نبدأ بشرحه أولاً؟",
            "كيف تطلب منا في 3 خطوات بسيطة وسريعة؟",
        ]
        for idx_i, s in enumerate(repair_data["slots_to_generate"]):
            repaired_posts.append(
                {
                    "slot_index": s["slot_index"],
                    "objective": f"هدف مستقل وفريد للخانة {s['slot_index']}",
                    "hook_3s": distinct_ar_hooks[idx_i % len(distinct_ar_hooks)],
                    "visual_body": _build_format_faithful_body(s["format"], s["slot_index"]),
                    "cta": f"احفظ البوست رقم {s['slot_index']} للرجوع إليه.",
                    "caption": f"كابشن عربي طبيعي وفريد لليوم {s['day_name']}.",
                    "hashtags": ["#محتوى_عربي", "#تجارة_إلكترونية"],
                }
            )
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-call-2-repair",
                "model": "openai/gpt-oss-120b",
                "choices": [{"index": 0, "message": {"role": "assistant", "content": json.dumps({"posts": repaired_posts})}, "finish_reason": "stop"}],
            },
        )

    mock_client = OpenAICompatibleLLMClient(
        enabled=True,
        base_url="https://api.groq.com/openai/v1",
        api_key="mock-key",
        model="openai/gpt-oss-120b",
        transport=httpx.MockTransport(handler),
    )

    app.dependency_overrides[get_llm_client] = lambda: mock_client
    try:
        with TestClient(app) as client:
            res = client.post(
                "/api/v1/content-plan/generate",
                json={
                    **SAMPLE_STRATEGY_PAYLOAD,
                    "language": "ar",
                    "brand_brief": raw_brief,
                    "num_posts": 6,
                },
            )
            assert res.status_code == 200, res.text
            data = res.json()

            assert len(call_log) == 2, f"Expected 1 initial call + 1 targeted repair call, got {len(call_log)}"
            assert data["generation_source"] == "groq"
            assert len(data["posts"]) == 6
            hooks = [p["hook_3s"] for p in data["posts"]]
            assert len(set(hooks)) == 6, f"Expected 6 unique hooks after repair, got {hooks}"
            for p in data["posts"]:
                assert raw_brief not in p["hook_3s"]
                if p["format"] == "static":
                    assert "شريحة 1" not in p["visual_body"]
                    assert "Slide 1" not in p["visual_body"]
    finally:
        app.dependency_overrides.clear()


def test_patch_edit_regenerate_and_calendar_queue_lifecycle():
    """Tests inline edit, single-post regenerate, calendar scheduling, cross-posting & queue JSON."""
    app.dependency_overrides[get_llm_client] = _make_mock_groq_plan_client
    try:
        with TestClient(app) as client:
            plan = client.post("/api/v1/content-plan/generate", json=SAMPLE_STRATEGY_PAYLOAD).json()
            plan_id = plan["plan_id"]
            post_0 = plan["posts"][0]
            post_1 = plan["posts"][1]

            patch_res = client.patch(
                f"/api/v1/content-plan/posts/{post_0['id']}",
                json={
                    "hook_3s": "Updated custom founder hook for linen launch",
                    "cta": "Save & share with your summer travel buddy.",
                    "hashtags": ["linen", "#summerdrop"],
                    "day_of_week": 4,
                    "time_slot": "21:00",
                },
            )
            assert patch_res.status_code == 200, patch_res.text
            edited = patch_res.json()
            assert edited["hook_3s"] == "Updated custom founder hook for linen launch"
            assert edited["hashtags"] == ["#linen", "#summerdrop"]
            assert edited["day_of_week"] == 4
            assert edited["day_name"] == "Friday"
            assert edited["time_slot"] == "21:00"
            assert edited["status"] == "edited"

            assert client.patch("/api/v1/content-plan/posts/does-not-exist", json={"cta": "Test"}).status_code == 404

            captured = []
            app.dependency_overrides[get_llm_client] = lambda: _make_mock_groq_regen_client(captured)

            regen_res = client.post(
                f"/api/v1/content-plan/posts/{post_1['id']}/regenerate",
                json={"instruction": "make hook punchier"},
            )
            assert regen_res.status_code == 200, regen_res.text
            regenerated = regen_res.json()
            assert regenerated["hook_3s"] == "Stop sweating in heavy shirts: try this 3-piece linen hack"
            assert "make hook punchier" in captured[0]

            latest = client.get("/api/v1/content-plan/latest").json()
            latest_map = {p["id"]: p for p in latest["posts"]}
            assert latest_map[post_0["id"]]["hook_3s"] == "Updated custom founder hook for linen launch"

            approve_res = client.patch(
                f"/api/v1/content-plan/posts/{post_0['id']}",
                json={"status": "approved", "platform": "both"},
            )
            assert approve_res.status_code == 200
            assert approve_res.json()["status"] == "approved"
            assert approve_res.json()["platform"] == "both"

            sched_res = client.post(
                "/api/v1/calendar/schedule",
                json={"plan_id": plan_id, "approve_all": False, "queue_status": "scheduled"},
            )
            assert sched_res.status_code == 200, sched_res.text
            sched_data = sched_res.json()
            assert sched_data["scheduled_count"] == 1
            assert sched_data["posts"][0]["id"] == post_0["id"]
            assert sched_data["posts"][0]["status"] == "scheduled"

            queue_toggle = client.patch(
                f"/api/v1/content-plan/posts/{post_0['id']}",
                json={"status": "published_queued"},
            )
            assert queue_toggle.status_code == 200
            assert queue_toggle.json()["status"] == "published_queued"

            cal_res = client.get(f"/api/v1/calendar/posts?plan_id={plan_id}")
            assert cal_res.status_code == 200
            cal_data = cal_res.json()
            assert cal_data["total"] == 1
            assert cal_data["posts"][0]["id"] == post_0["id"]

            queue_res = client.get(f"/api/v1/automation/queue?plan_id={plan_id}")
            assert queue_res.status_code == 200
            queue_data = queue_res.json()
            assert queue_data["total_queued"] == 2
            assert set(queue_data["platforms"]) == {"instagram", "tiktok"}
            assert all(item["cross_posted"] is True for item in queue_data["queue"])
            assert queue_data["queue"][0]["blueprint"]["hook_3s"] == "Updated custom founder hook for linen launch"
    finally:
        app.dependency_overrides.clear()
