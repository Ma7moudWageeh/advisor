"""AdVisor Backend — AI Content Director Service.

Bridges deterministic LightGBM ML strategy recommendations with Groq LLM
to produce editable, persisted 4-part weekly content plans and multi-platform
calendar queues.

Architecture Invariant (P1):
- Python deterministically computes weekly slot timing (from the 504-grid & top
  windows with hour diversity), format quotas (Hamilton largest-remainder), and
  ML confidence/rationale.
- Groq LLM acts as a Senior Social Media Strategist & Creative Director,
  fusing ML strategy outputs with the user's strategic brief (`brand_brief`)
  into 100% unique, format-faithful EN/AR 4-part blueprints.
- Strict post-generation validation enforces exact post count, hook/body
  uniqueness, format fidelity (`reel` / `carousel` / `static`), and no verbatim
  copy-paste of raw user notes, running targeted Groq repair calls for any
  defective slots.
- Clean 7-angle deterministic fallback triggers only when `LLM_ENABLED=false`
  or if the upstream gateway fails.
"""

from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
import json
import re
from typing import Any, Dict, List, Optional, Tuple
import uuid
import zoneinfo
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import NotFoundError, ValidationError
from backend.app.core.logging import logger
from backend.app.db.models import ContentPlan, ScheduledPost
from backend.app.repositories.strategy_repository import StrategyRepository
from backend.app.schemas.content_plan import (
    AutomationQueueItem,
    AutomationQueueResponse,
    CalendarPostsResponse,
    CalendarScheduleRequest,
    CalendarScheduleResponse,
    ContentPlanGenerateRequest,
    ContentPlanResponse,
    DAY_NAMES,
    PostRegenerateRequest,
    PostUpdateRequest,
    ScheduledPostResponse,
)
from backend.app.services.llm_client import LLMClientError, OpenAICompatibleLLMClient


# 7 distinct strategic angles forming a cohesive weekly content arc
WEEKLY_ARC_ROLES_EN = [
    "Brand Positioning & Kickoff: Introduce who you are, what problem you solve, and what followers can expect here.",
    "High-Value Quick Win: Deliver one immediate, actionable tip or shortcut tailored to your niche.",
    "Behind-the-Scenes & Trust Building: Show your craft, process, standards, or real workflow to earn credibility.",
    "Common Mistake / Myth-Busting: Call out one costly mistake your audience makes and show the smarter fix.",
    "Interactive Community & Relatable Moment: Spark comments and replies with a relatable insight or discussion prompt.",
    "Soft Offer & Next Step: Naturally showcase your core offering, results, or how followers can start working with you.",
    "Bookmarkable Weekly Checklist: Summarize a high-utility checklist or reference guide followers will save.",
]

WEEKLY_ARC_ROLES_AR = [
    "تقديم العلامة والانطلاقة: عرّف الجمهور من أنتم، ما القيمة التي تقدمونها، وماذا سيستفيدون من متابعتكم.",
    "قيمة عملية سريعة: قدّم نصيحة أو خطوة فورية سهلة التطبيق تحل مشكلة حقيقية في مجالك.",
    "كواليس العمل وبناء الثقة: شارك أسلوب شغلك، معايير الجودة، أو لقطة من داخل العمل لبناء المصداقية.",
    "تصحيح خطأ شائع: اكشف خطأً منتشراً يقع فيه جمهورك واشرح البديل الصحيح ببساطة.",
    "تفاعل مجتمعي وقصة قريبة للجمهور: افتح نقاشاً ممتعاً أو موقفاً واقعياً يشجع التعليقات والمشاركة.",
    "عرض ذكي ودعوة للتواصل: وضّح كيف تساعد خدماتك أو منتجاتك العميل واطلب منهم اتخاذ الخطوة التالية بلطف.",
    "مرجع أسبوعي قابل للحفظ: قدّم قائمة تحقق أو ملخصاً منظماً يحفظه المتابع للرجوع إليه لاحقاً.",
]

_NEW_PAGE_KEYWORDS = (
    "جديدة",
    "جديده",
    "لسه",
    "الهوية",
    "هوية",
    "اشغل",
    "أشغل",
    "بداية",
    "انطلاقة",
    "launch",
    "new page",
    "brand new",
    "just started",
    "brand identity",
    "kick off",
    "kickoff",
)

_SLIDE_MARKERS_RE = re.compile(
    r"(?:slide\s*\d+|شريحة\s*\d+|الشريحة\s*\d+|سلايد\s*\d+)",
    re.IGNORECASE,
)
_SCENE_OR_TIME_MARKERS_RE = re.compile(
    r"(?:scene\s*\d+|المشهد\s*\d+|مشهد\s*\d+|\(\s*\d+\s*[-–]\s*\d+\s*(?:s|sec|ث|ثان))",
    re.IGNORECASE,
)


def _safe_zoneinfo(tz_name: str) -> Any:
    try:
        return zoneinfo.ZoneInfo(tz_name)
    except Exception:
        return timezone.utc


def compute_next_scheduled_iso(
    day_of_week: int,
    time_slot: str,
    tz_name: str = "Africa/Cairo",
    reference_dt: Optional[datetime] = None,
) -> str:
    """Computes the ISO-8601 datetime for the upcoming occurrence of (day_of_week, HH:MM)."""
    tz = _safe_zoneinfo(tz_name)
    now_local = (reference_dt or datetime.now(timezone.utc)).astimezone(tz)
    hour, minute = 18, 0
    try:
        parts = time_slot.split(":")
        hour = max(0, min(23, int(parts[0])))
        minute = max(0, min(59, int(parts[1])))
    except Exception:
        pass

    days_ahead = (day_of_week - now_local.weekday()) % 7
    candidate = now_local.replace(hour=hour, minute=minute, second=0, microsecond=0) + timedelta(
        days=days_ahead
    )
    if candidate <= now_local:
        candidate += timedelta(days=7)
    return candidate.isoformat()


def _extract_json_object(raw_text: str) -> Dict[str, Any]:
    """Parses a JSON object from LLM text, stripping optional markdown fences."""
    text = (raw_text or "").strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    if fence_match:
        text = fence_match.group(1)
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            text = text[start : end + 1]
    parsed = json.loads(text)
    if not isinstance(parsed, dict):
        raise ValueError("Expected top-level JSON object from LLM.")
    return parsed


def _normalize_text_for_similarity(text: str) -> str:
    cleaned = re.sub(r"[^\w\s\u0600-\u06FF]", " ", (text or "").lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def _text_similarity(a: str, b: str) -> float:
    """Combines SequenceMatcher ratio and token Jaccard similarity (0.0 .. 1.0)."""
    na = _normalize_text_for_similarity(a)
    nb = _normalize_text_for_similarity(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    seq_ratio = SequenceMatcher(None, na, nb).ratio()
    tokens_a = set(na.split())
    tokens_b = set(nb.split())
    union = tokens_a | tokens_b
    jaccard = len(tokens_a & tokens_b) / len(union) if union else 0.0
    return max(seq_ratio, jaccard)


def _validate_format_fidelity(fmt: str, visual_body: str) -> Tuple[bool, Optional[str]]:
    """Verifies that visual_body strictly matches the slot's media format."""
    body = (visual_body or "").strip()
    if len(body) < 12:
        return False, f"visual_body is too short for format '{fmt}'."

    if fmt == "static":
        if _SLIDE_MARKERS_RE.search(body):
            return (
                False,
                "Static post must describe a single image visual brief — NEVER use Carousel slide markers like 'Slide 1' or 'شريحة 1'.",
            )
        if _SCENE_OR_TIME_MARKERS_RE.search(body):
            return (
                False,
                "Static post must describe a single image visual brief — NEVER use video scene markers or timestamps.",
            )
    elif fmt == "reel":
        if _SLIDE_MARKERS_RE.search(body):
            return (
                False,
                "Reel post must be a scene-by-scene video script — NEVER use Carousel slide markers.",
            )
    elif fmt == "carousel":
        if _SCENE_OR_TIME_MARKERS_RE.search(body) and not _SLIDE_MARKERS_RE.search(body):
            return (
                False,
                "Carousel post must be a slide-by-slide outline — NEVER use video scene timestamps.",
            )

    return True, None


def _copies_raw_brief_verbatim(text: str, brand_brief: Optional[str]) -> bool:
    """Detects when a long strategic user note is copy-pasted verbatim into a hook or title."""
    brief_norm = _normalize_text_for_similarity(brand_brief or "")
    text_norm = _normalize_text_for_similarity(text or "")
    if len(brief_norm) < 25 or not text_norm:
        return False
    if brief_norm in text_norm:
        return True
    brief_tokens = brief_norm.split()
    text_tokens = set(text_norm.split())
    if len(brief_tokens) >= 5:
        overlap = sum(1 for tok in brief_tokens if tok in text_tokens) / len(brief_tokens)
        if overlap >= 0.72:
            return True
    return False


def _is_new_page_brief(brand_brief: Optional[str]) -> bool:
    low = (brand_brief or "").lower()
    return any(kw in low for kw in _NEW_PAGE_KEYWORDS)


def _allocate_format_quotas(format_split: Dict[str, float], total_posts: int) -> List[str]:
    """Deterministic Hamilton largest-remainder allocation of Reel/Carousel/Static counts."""
    formats = ["reel", "carousel", "static"]
    raw_weights = {fmt: max(0.0, float(format_split.get(fmt, 0.0))) for fmt in formats}
    weight_sum = sum(raw_weights.values())
    if weight_sum <= 0:
        norm = {"reel": 0.45, "carousel": 0.35, "static": 0.20}
    else:
        norm = {fmt: raw_weights[fmt] / weight_sum for fmt in formats}

    exact = {fmt: norm[fmt] * total_posts for fmt in formats}
    counts = {fmt: int(exact[fmt]) for fmt in formats}
    remaining = total_posts - sum(counts.values())

    remainders = sorted(
        formats,
        key=lambda fmt: (exact[fmt] - counts[fmt], norm[fmt]),
        reverse=True,
    )
    for fmt in remainders[:remaining]:
        counts[fmt] += 1

    if total_posts >= 3:
        for fmt in formats:
            if counts[fmt] == 0 and norm[fmt] >= 0.10:
                donor = max(formats, key=lambda f: counts[f])
                if counts[donor] > 1:
                    counts[donor] -= 1
                    counts[fmt] += 1

    ordered: List[str] = []
    working = dict(counts)
    while len(ordered) < total_posts:
        for fmt in sorted(formats, key=lambda f: working[f], reverse=True):
            if working[fmt] > 0:
                ordered.append(fmt)
                working[fmt] -= 1
                if len(ordered) == total_posts:
                    break
    return ordered


def _select_diverse_hour_for_day(
    dow: int,
    fmt: str,
    base_hour: int,
    used_hours: Dict[int, int],
    full_grid_rows: Optional[List[Dict[str, Any]]] = None,
) -> Tuple[int, Optional[float]]:
    """Selects the strongest waking-hour ML slot for (dow, fmt) while avoiding monotonous identical hours."""
    # Prefer realistic audience waking hours (09:00 .. 22:00)
    waking_candidates: List[Tuple[int, float, float]] = []

    if full_grid_rows:
        # First look at matching (dow, fmt) in waking hours
        day_fmt_rows = [
            r
            for r in full_grid_rows
            if int(r["day_of_week"]) == dow
            and str(r["format"]).lower() == fmt
            and 9 <= int(r["hour_local"]) <= 22
        ]
        if not day_fmt_rows:
            day_fmt_rows = [
                r
                for r in full_grid_rows
                if int(r["day_of_week"]) == dow and 9 <= int(r["hour_local"]) <= 22
            ]

        # Deduplicate by hour keeping best score
        best_by_hour: Dict[int, Tuple[float, float]] = {}
        for r in day_fmt_rows:
            h = int(r["hour_local"]) % 24
            sc = float(r["predicted_score"])
            cf = float(r.get("confidence_score", 0.7))
            if h not in best_by_hour or sc > best_by_hour[h][0]:
                best_by_hour[h] = (sc, cf)

        for h, (sc, cf) in best_by_hour.items():
            waking_candidates.append((h, sc, cf))

    if waking_candidates:
        waking_candidates.sort(key=lambda item: item[1], reverse=True)
        top_score = waking_candidates[0][1]
        # Prefer unused hours whose ML score stays near the day's high-activity band;
        # among strong hours, reward separation of >= 2h from the most-used hour so the week feels natural.
        scored_pool = []
        for rank_i, (h, sc, cf) in enumerate(waking_candidates):
            uses = used_hours.get(h, 0)
            score_gap = max(0.0, top_score - sc)
            # Soft penalty per prior usage so an identical plateau (0.3214 vs 0.3200 vs 0.2808)
            # spreads across genuine ML active hours instead of pinning every day to 12:00.
            effective = sc - (uses * 0.08) - (0.015 if any(abs(h - uh) == 1 for uh, c in used_hours.items() if c > 0) else 0.0)
            if rank_i == 0 and uses == 0:
                effective += 0.02
            scored_pool.append((effective, -score_gap, h, cf))

        scored_pool.sort(reverse=True)
        _, _, chosen_h, chosen_cf = scored_pool[0]
        return chosen_h, round(max(0.0, min(1.0, chosen_cf)), 3)

    # Fallback when no full 504 grid was available (only top_windows passed)
    if used_hours.get(base_hour, 0) == 0 and 9 <= base_hour <= 22:
        return base_hour, None

    preferred_fallback_hours = [12, 19, 20, 14, 18, 11, 21, 13, 17, 16, 10]
    for h in preferred_fallback_hours:
        if used_hours.get(h, 0) == 0:
            return h, None
    return base_hour, None


def _build_deterministic_slots(
    top_windows: List[Dict[str, Any]],
    format_split: Dict[str, float],
    num_posts: int,
    audience_timezone: str,
    campaign_goal: str,
    language: str = "en",
    full_grid_rows: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """Selects `num_posts` weekly slots anchored to ML peak windows, diverse peak hours, and format split."""
    allocated_formats = _allocate_format_quotas(format_split, num_posts)

    normalized_windows: List[Dict[str, Any]] = []
    for idx, w in enumerate(top_windows or []):
        dow = int(w.get("day_of_week", idx % 7)) % 7
        hour = int(w.get("hour_local", 19)) % 24
        fmt = str(w.get("format") or w.get("recommended_format") or "reel").lower()
        if fmt not in ("reel", "carousel", "static"):
            fmt = "reel"
        conf = max(0.0, min(1.0, float(w.get("confidence_score", 0.72))))
        lift = float(w.get("lift_vs_grid_mean_pct", 15.0))
        rank = int(w.get("rank", idx + 1))
        normalized_windows.append(
            {
                "rank": rank,
                "day_of_week": dow,
                "hour_local": hour,
                "preferred_format": fmt,
                "confidence_score": round(conf, 3),
                "lift_vs_grid_mean_pct": round(lift, 1),
            }
        )

    # Pick unique days first from ML top windows, then fill remaining days across the week
    selected_days: List[Dict[str, Any]] = []
    used_days = set()
    for w in normalized_windows:
        if len(selected_days) >= num_posts:
            break
        if w["day_of_week"] not in used_days:
            used_days.add(w["day_of_week"])
            selected_days.append(w)

    default_hours = [19, 20, 18, 21, 14, 11, 17]
    for dow in range(7):
        if len(selected_days) >= num_posts:
            break
        if dow not in used_days:
            used_days.add(dow)
            selected_days.append(
                {
                    "rank": len(selected_days) + 1,
                    "day_of_week": dow,
                    "hour_local": default_hours[dow],
                    "preferred_format": "reel",
                    "confidence_score": 0.62,
                    "lift_vs_grid_mean_pct": 8.5,
                }
            )

    goal_labels = {
        "reach_discovery": "Reach & Discovery",
        "engagement_saves": "Engagement & Saves",
        "audience_loyalty": "Audience Loyalty",
    }
    goal_label = goal_labels.get(campaign_goal, campaign_goal)

    used_hours: Dict[int, int] = {}
    slots: List[Dict[str, Any]] = []
    for idx, slot in enumerate(selected_days):
        fmt = allocated_formats[idx]
        dow = slot["day_of_week"]
        day_name = DAY_NAMES[dow]

        chosen_hour, grid_conf = _select_diverse_hour_for_day(
            dow=dow,
            fmt=fmt,
            base_hour=slot["hour_local"],
            used_hours=used_hours,
            full_grid_rows=full_grid_rows,
        )
        used_hours[chosen_hour] = used_hours.get(chosen_hour, 0) + 1

        time_slot = f"{chosen_hour:02d}:00"
        scheduled_at = compute_next_scheduled_iso(dow, time_slot, audience_timezone)
        share_pct = round(float(format_split.get(fmt, 0.33)) * 100)
        conf_final = grid_conf if grid_conf is not None else slot["confidence_score"]
        rationale = (
            f"LightGBM Rank #{slot['rank']} window ({day_name} {time_slot} {audience_timezone}) "
            f"with +{slot['lift_vs_grid_mean_pct']:.1f}% lift vs weekly grid mean for {goal_label}; "
            f"{fmt.capitalize()} assigned to match {share_pct}% format mix quota."
        )
        slots.append(
            {
                "day_of_week": dow,
                "day_name": day_name,
                "time_slot": time_slot,
                "scheduled_at": scheduled_at,
                "format": fmt,
                "ml_confidence_score": conf_final,
                "rationale": rationale,
            }
        )

    # Sort chronologically FIRST, then assign sequential slot_index 1..N + distinct weekly arc angles!
    slots.sort(key=lambda s: (s["day_of_week"], s["time_slot"]))
    arc_roles = WEEKLY_ARC_ROLES_AR if language == "ar" else WEEKLY_ARC_ROLES_EN
    for seq_idx, s in enumerate(slots):
        s["slot_index"] = seq_idx + 1
        s["strategic_angle"] = arc_roles[seq_idx % len(arc_roles)]

    return slots


def _serialize_post(post: ScheduledPost) -> ScheduledPostResponse:
    dow = int(post.day_of_week) % 7
    return ScheduledPostResponse(
        id=post.id,
        plan_id=post.plan_id,
        platform=post.platform,
        format=post.format,
        day_of_week=dow,
        day_name=DAY_NAMES[dow],
        time_slot=post.time_slot,
        scheduled_at=post.scheduled_at,
        objective=post.objective,
        hook_3s=post.hook_3s,
        visual_body=post.visual_body,
        cta=post.cta,
        caption=post.caption,
        hashtags=list(post.hashtags or []),
        status=post.status,
        ml_confidence_score=float(post.ml_confidence_score),
        rationale=post.rationale,
        created_at=post.created_at.isoformat() if post.created_at else "",
        updated_at=post.updated_at.isoformat() if post.updated_at else "",
    )


def _serialize_plan(plan: ContentPlan) -> ContentPlanResponse:
    sorted_posts = sorted(plan.posts, key=lambda p: (p.day_of_week, p.time_slot))
    return ContentPlanResponse(
        plan_id=plan.plan_id,
        strategy_id=plan.strategy_id,
        platform=plan.platform,
        business_niche=plan.business_niche,
        campaign_goal=plan.campaign_goal,
        audience_timezone=plan.audience_timezone,
        language=plan.language,
        brand_brief=plan.brand_brief,
        generation_source=plan.generation_source,
        llm_model=plan.llm_model,
        created_at=plan.created_at.isoformat() if plan.created_at else "",
        updated_at=plan.updated_at.isoformat() if plan.updated_at else "",
        posts=[_serialize_post(p) for p in sorted_posts],
    )


class ContentDirectorService:
    """Orchestrates weekly AI content plan creation, inline editing, regeneration, and scheduling."""

    @staticmethod
    def _llm_call_kwargs(llm_client: OpenAICompatibleLLMClient, temperature: float = 0.7) -> Dict[str, Any]:
        kwargs: Dict[str, Any] = {
            "temperature": temperature,
            "response_format": {"type": "json_object"},
            "max_tokens": settings.LLM_MAX_TOKENS,
        }
        model_lower = (llm_client.model or "").lower()
        if settings.LLM_REASONING_EFFORT and ("gpt-oss" in model_lower or "o1" in model_lower or "o3" in model_lower):
            kwargs["reasoning_effort"] = settings.LLM_REASONING_EFFORT
        return kwargs

    @staticmethod
    def _fallback_post_creative(
        slot: Dict[str, Any],
        platform: str,
        business_niche: str,
        campaign_goal: str,
        language: str,
        brand_brief: Optional[str],
        instruction: Optional[str] = None,
    ) -> Dict[str, Any]:
        """7-angle deterministic fallback blueprint (used ONLY when LLM is disabled or fails).

        Strictly enforces format fidelity and NEVER copy-pastes raw user notes awkwardly.
        """
        fmt = slot["format"]
        slot_idx = max(1, int(slot.get("slot_index", 1)))
        angle_idx = (slot_idx - 1) % 7
        is_launch = _is_new_page_brief(brand_brief)

        niche_en = {
            "ecommerce": "online shopping & brand products",
            "b2b_saas": "B2B software & productivity",
            "fitness": "fitness & healthy habits",
            "creators": "content creation & personal brand",
        }.get(business_niche, business_niche)
        niche_ar = {
            "ecommerce": "المتاجر الإلكترونية والمنتجات",
            "b2b_saas": "الخدمات الرقمية وحلول الأعمال",
            "fitness": "اللياقة البدنية والصحة",
            "creators": "صناعة المحتوى والعلامة الشخصية",
        }.get(business_niche, business_niche)

        if language == "ar":
            cta_map_ar = {
                "engagement_saves": [
                    "احفظ هذا المنشور للرجوع إليه عندما تبدأ خطوتك الأولى.",
                    "احفظ هذه الخطوات في المفضلة لتطبيقها هذا الأسبوع.",
                    "احتفظ بهذا الدليل السريع وشاركه مع من يهمه الأمر.",
                    "احفظ البوست حتى لا تقع في هذا الخطأ مرة أخرى.",
                    "اكتب سؤالك في التعليقات واحفظ المنشور للمتابعة.",
                    "احفظ المنشور وتواصل معنا في الرسائل لمعرفة التفاصيل.",
                    "احفظ قائمة المراجعة الأسبوعية هذه لتكون مرجعك الدائم.",
                ],
                "audience_loyalty": [
                    "عرّفنا في التعليقات: ما أكثر موضوع تحب أن نبدأ به؟",
                    "شاركنا تجربتك في التعليقات وأرسل المنشور لصديقك.",
                    "ما رأيك في هذا الأسلوب؟ اكتب لنا في التعليقات.",
                    "هل وقعت في هذا الخطأ من قبل؟ شاركنا قصتك بالأسفل.",
                    "اختَر الإجابة الأقرب لك في التعليقات وسنرد على الجميع.",
                    "إذا كنت مستعداً للخطوة التالية اكتب «ابدأ» في التعليقات.",
                    "شارك هذه القائمة مع زميلك واكتب أي نقطة أعجبتك أكثر.",
                ],
                "reach_discovery": [
                    "تابع الصفحة الآن لتصلك كل خطواتنا القادمة أولاً بأول.",
                    "شارك هذا المنشور مع شخص يحتاج هذه المعلومة اليوم.",
                    "تابعنا لمزيد من الكواليس والخطوات العملية الأسبوعية.",
                    "أرسل البوست لصديقك حتى يتجنب هذا الخطأ الشائع.",
                    "شارك رأيك في التعليقات وتابع الصفحة للمحتوى الجديد.",
                    "تابع الحساب وتواصل معنا لتبدأ رحلتك معنا.",
                    "أرسل هذه القائمة لمن يهتم بالمجال وتابعنا للمزيد.",
                ],
            }
            ar_angles = [
                {
                    "obj": f"تقديم انطلاقة الصفحة وتعريف الجمهور بالقيمة الحقيقية في مجال {niche_ar}",
                    "hook": (
                        f"بعد الهوية البصرية.. حان الوقت نبدأ الشغل الحقيقي في {niche_ar}!"
                        if is_launch
                        else f"ليه تتابع صفحتنا؟ إليك ما ستستفيده معنا أسبوعياً في {niche_ar}"
                    ),
                    "reel": (
                        "المشهد 1 (0-3 ثوانٍ): افتتاحية حيوية مباشرة أمام الكاميرا بعنوان بارز يعلن بداية المحتوى الفعلي.\n"
                        "المشهد 2 (3-12 ثانية): تعريف سريع برسالة العلامة والمشكلة الأساسية التي تحلها للجمهور.\n"
                        "المشهد 3 (12-22 ثانية): عرض لمحة سريعة عن نوع الفيديوهات والنصائح القادمة كل أسبوع.\n"
                        "المشهد 4 (22-28 ثانية): ختام ودود يدعو الجمهور لمتابعة الصفحة وكتابة اهتماماتهم."
                    ),
                    "carousel": (
                        "الشريحة 1 (الغلاف): أهلاً بكم! هنا تبدأ رحلتنا العملية معكم.\n"
                        "الشريحة 2: لماذا أنشأنا هذه الصفحة؟ القصة باختصار.\n"
                        "الشريحة 3: لمن هذا المحتوى وما المشكلة التي نحلها؟\n"
                        "الشريحة 4: 3 وعود واضحة ستجدها في كل منشور نشاركه.\n"
                        "الشريحة 5: ماذا ينتظرك خلال الأسابيع القادمة؟\n"
                        "الشريحة 6 (الختام): احفظ المنشور وشاركنا ما تود رؤيته أولاً."
                    ),
                    "static": (
                        "الفكرة البصرية: بوست ترحيبي نظيف يعرض وعد العلامة التجارية في 3 نقاط قصيرة بخلفية هادئة وتباين واضح.\n"
                        "العنوان على التصميم: «البداية الحقيقية تبدأ من هنا — ما الذي ينتظرك معنا؟»\n"
                        "ملاحظة الإخراج: استخدم ألوان الهوية الرئيسية مع مساحات بيضاء مريحة للقراءة على الموبايل."
                    ),
                    "caption": f"سعداء جداً بانطلاق المحتوى العملي على الصفحة! هدفنا في مجال {niche_ar} أن نقدم لك خطوات واضحة ومفيدة بدون تعقيد.",
                },
                {
                    "obj": f"تقديم فائدة عملية سريعة تبني قيمة فورية في مجال {niche_ar}",
                    "hook": f"3 خطوات بسيطة تصنع فرقاً فورياً في نتائجك بمجال {niche_ar}",
                    "reel": (
                        "المشهد 1 (0-3 ثوانٍ): لقطة سريعة مع نص بارز على الشاشة يطرح الخطوات الثلاث.\n"
                        "المشهد 2 (3-12 ثانية): شرح الخطوة الأولى بمثال عملي واضح وسريع.\n"
                        "المشهد 3 (12-22 ثانية): تطبيق الخطوتين الثانية والثالثة بلقطات قريبة مرتبة.\n"
                        "المشهد 4 (22-28 ثانية): تلخيص بصري سريع مع تذكير بحفظ الفيديو."
                    ),
                    "carousel": (
                        "الشريحة 1 (الغلاف): 3 خطوات عملية تبدأ بها اليوم.\n"
                        "الشريحة 2: الخطوة الأولى — الأساس الذي يغفله الكثيرون.\n"
                        "الشريحة 3: الخطوة الثانية — كيف توفر وقتك وجهدك.\n"
                        "الشريحة 4: الخطوة الثالثة — اللمسة التي ترفع الجودة.\n"
                        "الشريحة 5: مثال تطبيقي مختصر يوضح الفارق.\n"
                        "الشريحة 6 (الختام): احفظ المنشور وابدأ بالتنفيذ اليوم."
                    ),
                    "static": (
                        "الفكرة البصرية: بطاقة مرجعية أنيقة مقسمة إلى 3 صفوف مرقمة بأيقونات بسيطة.\n"
                        "العنوان على التصميم: «3 خطوات سريعة لنتائج أفضل من اليوم الأول»\n"
                        "ملاحظة الإخراج: خط عريض للعنوان الرئيسي ونص مختصر أسفل كل رقم لسهولة الحفظ."
                    ),
                    "caption": f"لو أردت بداية قوية في {niche_ar} بدون تشتيت، ركّز أولاً على هذه الخطوات الثلاث العملية وجرّبها هذا الأسبوع.",
                },
                {
                    "obj": f"بناء الثقة عبر كواليس العمل وأسلوب التنفيذ في {niche_ar}",
                    "hook": "كيف نجهّز شغلنا من الكواليس خطوة بخطوة قبل أن يصلك؟",
                    "reel": (
                        "المشهد 1 (0-3 ثوانٍ): لقطة كواليس حقيقية من مكان العمل مع عنوان يجذب الفضول.\n"
                        "المشهد 2 (3-12 ثانية): استعراض سريع لمرحلة التخطيط والاهتمام بالتفاصيل الصغيرة.\n"
                        "المشهد 3 (12-22 ثانية): لقطة التنفيذ والمراجعة النهائية لضمان الجودة.\n"
                        "المشهد 4 (22-28 ثانية): النتيجة النهائية بابتسامة ودعوة للتفاعل."
                    ),
                    "carousel": (
                        "الشريحة 1 (الغلاف): نظرة داخل كواليس عملنا اليومي.\n"
                        "الشريحة 2: المرحلة الأولى — الفهم الدقيق لاحتياج العميل.\n"
                        "الشريحة 3: المرحلة الثانية — اختيار الخامات أو الأدوات الأنسب.\n"
                        "الشريحة 4: المرحلة الثالثة — اختبار الجودة قبل التسليم.\n"
                        "الشريحة 5: لماذا تفرق هذه التفاصيل معك فعلياً؟\n"
                        "الشريحة 6 (الختام): اسألنا أي سؤال عن كواليس العمل في التعليقات."
                    ),
                    "static": (
                        "الفكرة البصرية: صورة حقيقية من كواليس العمل بإضاءة طبيعية مع إطار خفيف وعبارة قصيرة في الأسفل.\n"
                        "العنوان على التصميم: «الجودة الحقيقية تبدأ من التفاصيل التي لا يراها أحد»\n"
                        "ملاحظة الإخراج: اجعل الصورة هي البطل الأساسي بنسبة 80% مع نص هادئ وواضح."
                    ),
                    "caption": "نؤمن أن الثقة تُبنى بالشفافية. هذه لمحة حقيقية من طريقة عملنا اليومية والمعايير التي نلتزم بها في كل تفصيلة.",
                },
                {
                    "obj": f"تصحيح خطأ شائع يواجه الجمهور في مجال {niche_ar}",
                    "hook": f"أكبر خطأ يضيع مجهودك في {niche_ar}.. وكيف تتجنبه بسهولة!",
                    "reel": (
                        "المشهد 1 (0-3 ثوانٍ): تعبير مفاجئ أو حركة توقف مع نص «توقف عن فعل هذا الخطأ».\n"
                        "المشهد 2 (3-12 ثانية): تمثيل سريع للخطأ الشائع ولماذا يعطي نتائج ضعيفة.\n"
                        "المشهد 3 (12-22 ثانية): استعراض البديل الصحيح بخطوتين واضحتين.\n"
                        "المشهد 4 (22-28 ثانية): مقارنة سريعة قبل وبعد مع دعوة لحفظ الفيديو."
                    ),
                    "carousel": (
                        "الشريحة 1 (الغلاف): خطأ شائع يقع فيه 8 من كل 10 مبتدئين.\n"
                        "الشريحة 2: ما هو هذا الخطأ ولماذا يبدو منطقياً في البداية؟\n"
                        "الشريحة 3: الأثر السلبي الذي يظهر بعد أسابيع قليلة.\n"
                        "الشريحة 4: البديل الصحيح خطوة بخطوة.\n"
                        "الشريحة 5: مقارنة سريعة بين الأسلوب القديم والأسلوب الذكي.\n"
                        "الشريحة 6 (الختام): احفظ المنشور لتتجنب هذا الخطأ مستقبلاً."
                    ),
                    "static": (
                        "الفكرة البصرية: تصميم مقارنة من عمودين (الأسلوب الخاطئ بلون هادئ مقابل الأسلوب الصحيح بلون مميز).\n"
                        "العنوان على التصميم: «توقف عن هذا الخطأ — وجرّب هذا البديل»\n"
                        "ملاحظة الإخراج: استخدم علامتي (×) و(✓) بوضوح لتوصيل الفكرة في أقل من ثانيتين."
                    ),
                    "caption": f"الكثيرون يبذلون مجهوداً كبيراً في {niche_ar} لكنهم يقعون في هذا الخطأ البسيط. تعديل صغير في الطريقة يختصر عليك وقتاً طويلاً.",
                },
                {
                    "obj": "تحفيز التفاعل والمحادثة المباشرة مع المتابعين الجدد",
                    "hook": "سؤال سريع لك: ما أكبر تحدٍ يواجهك حالياً وتريد له حلاً عملياً؟",
                    "reel": (
                        "المشهد 1 (0-3 ثوانٍ): حديث مباشر وقريب للكاميرا بطرح السؤال بأسلوب عفوي.\n"
                        "المشهد 2 (3-10 ثوانٍ): ذكر خيارين أو ثلاثة يواجههم معظم الناس يومياً.\n"
                        "المشهد 3 (10-18 ثانية): وعد واضح بتحويل أكثر إجابة متكررة إلى فيديو تفصيلي قادم.\n"
                        "المشهد 4 (18-22 ثانية): إشارة للتعليقات مع دعوة للمشاركة."
                    ),
                    "carousel": (
                        "الشريحة 1 (الغلاف): نريد أن نسمع منك مباشرة!\n"
                        "الشريحة 2: التحدي الأول — ضيق الوقت وكثرة التفاصيل.\n"
                        "الشريحة 3: التحدي الثاني — الحيرة في اختيار البداية الصحيحة.\n"
                        "الشريحة 4: التحدي الثالث — الاستمرارية والحفاظ على النتائج.\n"
                        "الشريحة 5: أي واحد من هذه الثلاثة يصف وضعك اليوم؟\n"
                        "الشريحة 6 (الختام): اكتب الرقم في التعليقات وسنخصص له المحتوى القادم."
                    ),
                    "static": (
                        "الفكرة البصرية: بطاقة سؤال تفاعلية نظيفة بتصميم يشبه ملاحظة سريعة مع 3 خيارات مرقمة.\n"
                        "العنوان على التصميم: «أي تحدٍ يواجهك أكثر هذا الأسبوع؟ 1، 2 أم 3؟»\n"
                        "ملاحظة الإخراج: تباين عالٍ ومقاس خط كبير يشجع المتابع على التوقف والرد فوراً."
                    ),
                    "caption": "صفحتنا هنا لتكون مفيدة لك فعلاً. شاركنا في التعليقات أكبر تحدٍ يواجهك الآن وسنجهّز لك حلاً عملياً في منشورات الأسبوع القادم.",
                },
                {
                    "obj": f"تعريف الجمهور بكيفية الاستفادة من خدماتنا أو منتجاتنا في {niche_ar}",
                    "hook": "جاهز تنتقل من الفكرة للتنفيذ؟ إليك كيف نساعدك خطوة بخطوة",
                    "reel": (
                        "المشهد 1 (0-3 ثوانٍ): لقطة واضحة تعرض النتيجة النهائية التي يبحث عنها العميل.\n"
                        "المشهد 2 (3-12 ثانية): شرح مبسط لكيفية بدء التجربة معنا في 3 خطوات سهلة.\n"
                        "المشهد 3 (12-22 ثانية): إبراز أهم ميزة تجعل التعامل معنا مريحاً ومضموناً.\n"
                        "المشهد 4 (22-28 ثانية): دعوة هادئة للتواصل عبر الرسائل المباشرة."
                    ),
                    "carousel": (
                        "الشريحة 1 (الغلاف): كيف نساعدك تحقق نتيجتك بأسهل طريقة؟\n"
                        "الشريحة 2: الخطوة 1 — تواصل معنا وحدد احتياجك.\n"
                        "الشريحة 3: الخطوة 2 — نجهّز لك الخطة أو الاختيار الأنسب.\n"
                        "الشريحة 4: الخطوة 3 — التنفيذ والمتابعة حتى تمام الرضا.\n"
                        "الشريحة 5: أسئلة سريعة يتكرر طرحها قبل البداية.\n"
                        "الشريحة 6 (الختام): أرسل لنا رسالة الآن وسنرد عليك فوراً."
                    ),
                    "static": (
                        "الفكرة البصرية: تصميم عرض تعريفي هادئ يبرز 3 خطوات واضحة للطلب أو التواصل مع إبراز المنتج أو الخدمة.\n"
                        "العنوان على التصميم: «ابدأ معنا في 3 خطوات بسيطة»\n"
                        "ملاحظة الإخراج: اترك مساحة واضحة في الأسفل لرمز الرسائل المباشرة مع تصميم عصري غير مزدحم."
                    ),
                    "caption": "إذا كنت تبحث عن بداية منظمة ونتائج ملموسة، فريقنا جاهز لمساعدتك من أول خطوة. تواصل معنا في الرسائل لمعرفة الخيار الأنسب لك.",
                },
                {
                    "obj": f"تقديم قائمة تحقق مرجعية أسبوعية في مجال {niche_ar}",
                    "hook": "قائمة سريعة من 4 نقاط تراجعها كل أسبوع قبل أن تبدأ!",
                    "reel": (
                        "المشهد 1 (0-3 ثوانٍ): نص سريع على الشاشة «احفظ هذه القائمة للأسبوع القادم».\n"
                        "المشهد 2 (3-12 ثانية): استعراض النقطتين الأولى والثانية بإيقاع سريع وواضح.\n"
                        "المشهد 3 (12-22 ثانية): استعراض النقطتين الثالثة والرابعة مع علامات صح متحركة.\n"
                        "المشهد 4 (22-26 ثانية): شاشة ختامية تجمع النقاط الأربع لسهولة الحفظ."
                    ),
                    "carousel": (
                        "الشريحة 1 (الغلاف): قائمة المراجعة الأسبوعية الذهبية.\n"
                        "الشريحة 2: النقطة 1 — حدد أولوية واحدة واضحة.\n"
                        "الشريحة 3: النقطة 2 — جهّز أدواتك قبل البدء.\n"
                        "الشريحة 4: النقطة 3 — راجع التفاصيل الصغيرة.\n"
                        "الشريحة 5: النقطة 4 — قيّم نتيجتك في نهاية الأسبوع.\n"
                        "الشريحة 6 (الختام): احفظ القائمة وارجع لها كل بداية أسبوع."
                    ),
                    "static": (
                        "الفكرة البصرية: تصميم قائمة تحقق (Checklist) منظمة من 4 مربعات اختيار بتصميم نظيف يسهل حفظه كصورة.\n"
                        "العنوان على التصميم: «قائمتك الأسبوعية السريعة — 4 نقاط لا تنسَها»\n"
                        "ملاحظة الإخراج: استخدم أيقونات صح متناسقة وتباعداً مريحاً بين السطور."
                    ),
                    "caption": "الاستمرارية تصبح أسهل بكثير عندما تملك قائمة واضحة ترجع إليها كل أسبوع. احفظ هذا البوست ليكون دليلك العملي.",
                },
            ]
            chosen = ar_angles[angle_idx]
            cta_list = cta_map_ar.get(campaign_goal, cta_map_ar["engagement_saves"])
            cta = cta_list[angle_idx % len(cta_list)]
            hook = chosen["hook"]
            if instruction:
                hook = f"{hook} — {instruction[:45]}"
            return {
                "objective": chosen["obj"],
                "hook_3s": hook,
                "visual_body": chosen[fmt],
                "cta": cta,
                "caption": f"{chosen['caption']}\n\n{cta}",
                "hashtags": [f"#{business_niche}", f"#{platform}", "#محتوى_عربي", "#تسويق_رقمي", "#نمو"],
            }

        # English 7-angle deterministic fallback
        cta_map_en = {
            "engagement_saves": [
                "Save this post so you can revisit it whenever you plan your next step.",
                "Bookmark these 3 steps and put them into action this week.",
                "Save this behind-the-scenes breakdown for future reference.",
                "Save this reminder so you never repeat this common mistake.",
                "Save this post and drop your answer in the comments below.",
                "Bookmark this guide and send us a DM whenever you are ready.",
                "Save this weekly checklist so it is always one tap away.",
            ],
            "audience_loyalty": [
                "Tell us in the comments: which topic should we tackle first?",
                "Share this with a friend and tell us which step helped you most.",
                "What part of our process surprised you most? Let us know below.",
                "Have you run into this mistake before? Drop your story in the comments.",
                "Vote 1, 2, or 3 in the comments — we reply to everyone.",
                "Drop 'READY' in the comments if you want our starter checklist.",
                "Send this checklist to a teammate and share your #1 focus this week.",
            ],
            "reach_discovery": [
                "Follow along for practical weekly playbooks you can actually use.",
                "Send this to someone who needs this shortcut today.",
                "Follow for more real behind-the-scenes workflows every week.",
                "Share this post with a friend before they make the same mistake.",
                "Comment your pick and follow so you do not miss next week's breakdown.",
                "Follow our page and message us anytime to get started.",
                "Share this checklist with your network and follow for weekly tips.",
            ],
        }
        en_angles = [
            {
                "obj": f"Introduce the brand's mission and set clear expectations in {niche_en}",
                "hook": (
                    f"Brand identity is live — now here is what we are building together in {niche_en}"
                    if is_launch
                    else f"New here? Here is what you will get from us every week in {niche_en}"
                ),
                "reel": (
                    "Scene 1 (0-3s): Energetic direct-to-camera intro announcing the kickoff of our weekly content.\n"
                    "Scene 2 (3-12s): Quick 1-sentence story on who we help and the core problem we solve.\n"
                    "Scene 3 (12-22s): Fast preview of the practical tips and real examples coming each week.\n"
                    "Scene 4 (22-28s): Warm sign-off inviting viewers to follow and share what they want next."
                ),
                "carousel": (
                    "Slide 1 (Cover): Welcome — here is where the real work begins.\n"
                    "Slide 2: Why we started this page and who it is built for.\n"
                    "Slide 3: The #1 frustration we are here to solve.\n"
                    "Slide 4: 3 promises you can expect from every post.\n"
                    "Slide 5: What is coming up over the next few weeks.\n"
                    "Slide 6 (CTA): Save this post and tell us what you want to see first."
                ),
                "static": (
                    "Visual Concept: Clean editorial welcome card featuring 3 short brand promises on a crisp minimal backdrop.\n"
                    "Main Headline on Image: 'Welcome In — Here Is What We Are Building Together'\n"
                    "Layout Note: Generous whitespace, bold brand accent on the headline, easy 2-second mobile scan."
                ),
                "caption": f"Excited to kick off our real weekly content in {niche_en}! No fluff — just clear, practical value designed to help you get real results.",
            },
            {
                "obj": f"Deliver an immediate quick win for {niche_en} followers",
                "hook": f"3 quick moves that upgrade your results in {niche_en} today",
                "reel": (
                    "Scene 1 (0-3s): Bold kinetic text hook over fast B-roll showing the 3 moves.\n"
                    "Scene 2 (3-12s): Break down Move #1 with a concrete, visual example.\n"
                    "Scene 3 (12-22s): Demonstrate Moves #2 and #3 with crisp on-screen labels.\n"
                    "Scene 4 (22-28s): Quick 3-point recap card leading into the CTA."
                ),
                "carousel": (
                    "Slide 1 (Cover): 3 quick wins you can apply before tonight.\n"
                    "Slide 2: Step 1 — Fix the foundation most people skip.\n"
                    "Slide 3: Step 2 — Cut wasted effort with a repeatable habit.\n"
                    "Slide 4: Step 3 — Add the finishing detail that lifts quality.\n"
                    "Slide 5: Quick real-world example tying all 3 together.\n"
                    "Slide 6 (CTA): Bookmark this guide for your next session."
                ),
                "static": (
                    "Visual Concept: Clean 3-row numbered cheat sheet card with minimalist icons next to each action step.\n"
                    "Main Headline on Image: '3 Quick Wins to Try This Week'\n"
                    "Layout Note: High-contrast typography with clear visual hierarchy for effortless bookmarking."
                ),
                "caption": f"If you want momentum in {niche_en} without overcomplicating things, start with these 3 focused steps this week.",
            },
            {
                "obj": f"Build trust through authentic behind-the-scenes craft in {niche_en}",
                "hook": "A quick look behind the scenes at how we get the details right",
                "reel": (
                    "Scene 1 (0-3s): Authentic workspace POV clip with crisp caption overlay.\n"
                    "Scene 2 (3-12s): Show the preparation and planning stage up close.\n"
                    "Scene 3 (12-22s): Walk through the quality check before anything goes live.\n"
                    "Scene 4 (22-28s): Reveal the finished result with an inviting CTA."
                ),
                "carousel": (
                    "Slide 1 (Cover): Inside our real day-to-day workflow.\n"
                    "Slide 2: Stage 1 — Listening closely before building.\n"
                    "Slide 3: Stage 2 — Picking the right tools and materials.\n"
                    "Slide 4: Stage 3 — Our non-negotiable quality review.\n"
                    "Slide 5: Why these small details make a big difference.\n"
                    "Slide 6 (CTA): Ask us anything about our process in the comments."
                ),
                "static": (
                    "Visual Concept: Candid natural-light photo from behind the scenes with a subtle bottom caption strip.\n"
                    "Main Headline on Image: 'Great Results Start With the Details Nobody Sees'\n"
                    "Layout Note: Let the authentic photography fill 80% of the frame with clean minimal typography."
                ),
                "caption": "Trust comes from transparency. Here is an unfiltered look at how we approach our work every day and the standards we never cut corners on.",
            },
            {
                "obj": f"Bust a common mistake holding back {niche_en} audiences",
                "hook": f"Stop making this costly mistake in {niche_en} (try this instead)",
                "reel": (
                    "Scene 1 (0-3s): Pattern-interrupt gesture with bold text calling out the mistake.\n"
                    "Scene 2 (3-12s): Show why the common approach silently slows results down.\n"
                    "Scene 3 (12-22s): Demonstrate the smarter alternative in two clear steps.\n"
                    "Scene 4 (22-28s): Side-by-side summary leading into the CTA."
                ),
                "carousel": (
                    "Slide 1 (Cover): The common mistake slowing most beginners down.\n"
                    "Slide 2: Why almost everyone falls into this trap early on.\n"
                    "Slide 3: What happens when you keep repeating it.\n"
                    "Slide 4: The simpler, smarter alternative.\n"
                    "Slide 5: Old approach vs. new approach comparison.\n"
                    "Slide 6 (CTA): Save this so you never repeat it."
                ),
                "static": (
                    "Visual Concept: Two-column comparison graphic ('Instead of This' on muted slate vs. 'Do This' in brand accent).\n"
                    "Main Headline on Image: 'Stop Doing This — Try This Simple Shift'\n"
                    "Layout Note: Crisp X and Check icons so the takeaway lands in under 2 seconds."
                ),
                "caption": f"Most people work hard in {niche_en} while unknowingly repeating this one avoidable mistake. Making this small adjustment changes everything.",
            },
            {
                "obj": "Spark real comments and audience dialogue",
                "hook": "Quick question: what is the #1 thing you want help with right now?",
                "reel": (
                    "Scene 1 (0-3s): Friendly close-up asking the audience directly.\n"
                    "Scene 2 (3-10s): List 3 common roadblocks people run into every week.\n"
                    "Scene 3 (10-18s): Promise to turn the top-voted comment into next week's deep dive.\n"
                    "Scene 4 (18-22s): Point down to the comments for quick replies."
                ),
                "carousel": (
                    "Slide 1 (Cover): We want to build next week's content around YOU.\n"
                    "Slide 2: Option 1 — Saving time and staying consistent.\n"
                    "Slide 3: Option 2 — Knowing exactly where to start.\n"
                    "Slide 4: Option 3 — Turning effort into real results.\n"
                    "Slide 5: Which one describes your week right now?\n"
                    "Slide 6 (CTA): Comment 1, 2, or 3 and we will cover it next."
                ),
                "static": (
                    "Visual Concept: Clean interactive note-style prompt card displaying 3 clearly numbered choices.\n"
                    "Main Headline on Image: 'Which Challenge Hits Closest Today? 1, 2, or 3?'\n"
                    "Layout Note: Large scannable typography on a bright, airy card built to stop thumbs."
                ),
                "caption": "We want every post here to actually help you. Drop your biggest current challenge below and we will build next week's walkthrough around it.",
            },
            {
                "obj": f"Introduce a soft offer and clear next step in {niche_en}",
                "hook": "Ready to go from ideas to real action? Here is how we help",
                "reel": (
                    "Scene 1 (0-3s): Show the clear before-and-after outcome your audience wants.\n"
                    "Scene 2 (3-12s): Walk through the 3 simple steps to get started with us.\n"
                    "Scene 3 (12-22s): Highlight the key benefit that makes the experience effortless.\n"
                    "Scene 4 (22-28s): Friendly end card inviting viewers to DM for details."
                ),
                "carousel": (
                    "Slide 1 (Cover): How working with us works in 3 simple steps.\n"
                    "Slide 2: Step 1 — Tell us your goal in a quick message.\n"
                    "Slide 3: Step 2 — Get a tailored plan or recommendation.\n"
                    "Slide 4: Step 3 — Smooth execution with clear support.\n"
                    "Slide 5: Quick answers to the top questions people ask.\n"
                    "Slide 6 (CTA): Send us a DM anytime to get started."
                ),
                "static": (
                    "Visual Concept: Minimalist 3-step showcase card highlighting how to get started without visual clutter.\n"
                    "Main Headline on Image: 'Start in 3 Simple Steps'\n"
                    "Layout Note: Balanced spacing with a subtle DM callout badge at the bottom."
                ),
                "caption": "When you are ready to turn plans into consistent results, we make starting simple. Message us anytime and we will point you to the best fit.",
            },
            {
                "obj": f"Provide a high-save weekly checklist for {niche_en}",
                "hook": "4 quick things to check every week before you hit go",
                "reel": (
                    "Scene 1 (0-3s): Crisp text hook 'Save this 4-point weekly checklist'.\n"
                    "Scene 2 (3-12s): Rapid rundown of Check #1 and Check #2.\n"
                    "Scene 3 (12-22s): Rapid rundown of Check #3 and Check #4 with animated checkmarks.\n"
                    "Scene 4 (22-26s): Full 4-point summary frame viewers can screenshot or save."
                ),
                "carousel": (
                    "Slide 1 (Cover): Your 4-point weekly checklist.\n"
                    "Slide 2: Check 1 — Pick one clear priority.\n"
                    "Slide 3: Check 2 — Prep your essentials ahead of time.\n"
                    "Slide 4: Check 3 — Double-check the small details.\n"
                    "Slide 5: Check 4 — Review what worked at week's end.\n"
                    "Slide 6 (CTA): Save this checklist for every Monday morning."
                ),
                "static": (
                    "Visual Concept: Clean checklist card with 4 crisp checkboxes and short scannable items.\n"
                    "Main Headline on Image: 'Your Weekly 4-Point Reset Checklist'\n"
                    "Layout Note: Calm light background, generous line spacing, designed specifically to be bookmarked."
                ),
                "caption": "Consistency gets dramatically easier when you follow a simple repeatable checklist every week. Save this one for your next planning session.",
            },
        ]
        chosen = en_angles[angle_idx]
        cta_list = cta_map_en.get(campaign_goal, cta_map_en["engagement_saves"])
        cta = cta_list[angle_idx % len(cta_list)]
        hook = chosen["hook"]
        if instruction:
            hook = f"{hook} ({instruction[:45]})"
        return {
            "objective": chosen["obj"],
            "hook_3s": hook,
            "visual_body": chosen[fmt],
            "cta": cta,
            "caption": f"{chosen['caption']}\n\n{cta}",
            "hashtags": [f"#{business_niche}", f"#{platform}", "#contentstrategy", "#socialgrowth", "#weeklyplan"],
        }

    @staticmethod
    def _build_weekly_prompt(
        req: ContentPlanGenerateRequest,
        slots: List[Dict[str, Any]],
    ) -> List[Dict[str, str]]:
        if req.language == "ar":
            lang_instruction = (
                "Write ALL creative fields (objective, hook_3s, visual_body, cta, caption, hashtags) in crisp, natural, modern Arabic "
                "used by real Arab social media creators and brands. Do NOT mix English labels like 'Slide 1 (Cover)' or 'Scene 1' into Arabic posts — "
                "use pure Arabic headers ('الشريحة 1 (الغلاف):' for carousel, 'المشهد 1 (0-3 ثوانٍ):' for reel, and 'الفكرة البصرية: / العنوان على التصميم: / ملاحظة الإخراج:' for static)."
            )
        else:
            lang_instruction = (
                "Write ALL creative fields (objective, hook_3s, visual_body, cta, caption, hashtags) in crisp, natural, high-converting English."
            )

        hook_rules_summary = [
            r.get("recommendation_text") or r.get("text") or ""
            for r in (req.hook_rules or [])
            if isinstance(r, dict)
        ]
        hook_rules_summary = [h for h in hook_rules_summary if h][:5]

        slots_brief = [
            {
                "slot_index": s["slot_index"],
                "day_of_week": s["day_of_week"],
                "day_name": s["day_name"],
                "time_slot": s["time_slot"],
                "format": s["format"],
                "strategic_angle": s["strategic_angle"],
            }
            for s in slots
        ]

        system_prompt = (
            "You are a Senior Social Media Strategist & Creative Director for AdVisor.\n"
            "Your job is to fuse TWO inputs into a cohesive, ready-to-publish weekly content plan:\n"
            "  (A) LightGBM ML Strategy Output (platform, niche, campaign goal, peak slots, format mix, hook rules).\n"
            "  (B) User Strategic Note (`user_strategic_note`): analyze and interpret it as real business context "
            "(account maturity/stage, launch situation, tone, offer, or constraint).\n\n"
            "NON-NEGOTIABLE RULES:\n"
            "1. NEVER copy-paste or repeat the user's raw `user_strategic_note` verbatim inside any hook, title, or script. "
            "Transform their intent into original, natural, platform-native content ideas.\n"
            "2. STRATEGIC WEEKLY ARC & 100% UNIQUENESS: Generate EXACTLY one post per `slot_index` provided. "
            "Every single post MUST cover a distinct strategic angle across the week with a completely unique `hook_3s`, unique `visual_body`, unique `caption`, and unique `cta`. "
            "Repeating or paraphrasing the same hook or topic across two days is strictly forbidden.\n"
            "3. STRICT FORMAT FIDELITY:\n"
            "   - `reel`: Scene-by-scene short-form video script with timestamps (3-4 concise scenes). NEVER mention carousel slides.\n"
            "   - `carousel`: Slide-by-slide outline (5-6 concise slides from Cover to CTA). NEVER mention video timestamps.\n"
            "   - `static`: Single-image visual art direction ONLY (visual concept, main headline on the image, layout/color note). "
            "STRICTLY FORBIDDEN to include 'Slide 1', 'شريحة 1', 'الشريحة 1', 'Scene 1', 'المشهد 1', or video timestamps in a `static` post.\n"
            "4. GOAL-ALIGNED CTA: engagement_saves -> Save/Bookmark CTA; audience_loyalty -> Comment/Share CTA; reach_discovery -> Follow/Share CTA.\n"
            "5. NEVER invent fake performance statistics, view guarantees, or hallucinated percentages.\n"
            f"6. {lang_instruction}\n"
            "7. Return ONLY a valid JSON object with key `posts` containing an array of EXACTLY the requested number of items."
        )

        user_payload = {
            "ml_strategy": {
                "platform": req.platform,
                "business_niche": req.business_niche,
                "campaign_goal": req.campaign_goal,
                "audience_timezone": req.audience_timezone,
                "format_split": req.format_split,
                "empirical_hook_rules": hook_rules_summary,
            },
            "user_strategic_note": (
                req.brand_brief.strip()
                if req.brand_brief and req.brand_brief.strip()
                else "No extra note provided — craft a balanced, high-value weekly arc for this niche and goal."
            ),
            "scheduled_slots": slots_brief,
            "required_json_schema": {
                "posts": [
                    {
                        "slot_index": 1,
                        "objective": "1-sentence strategic goal for this specific post",
                        "hook_3s": "Scroll-stopping opening hook (<110 chars, unique)",
                        "visual_body": "Concise, format-faithful script / slides / single-image art direction",
                        "cta": "Clear goal-aligned call to action",
                        "caption": "Natural, publish-ready caption (2-4 sentences)",
                        "hashtags": ["#tag1", "#tag2", "#tag3", "#tag4", "#tag5"],
                    }
                ]
            },
        }

        return [
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": (
                    f"Create a complete weekly plan of EXACTLY {len(slots)} unique posts (slot_index 1 through {len(slots)}) "
                    f"matching every slot's exact format and strategic_angle:\n"
                    + json.dumps(user_payload, ensure_ascii=False, indent=2)
                ),
            },
        ]

    @staticmethod
    def _build_repair_prompt(
        req: ContentPlanGenerateRequest,
        defective_slots: List[Tuple[Dict[str, Any], str]],
        accepted_posts: Dict[int, Dict[str, Any]],
    ) -> List[Dict[str, str]]:
        """Targeted repair prompt regenerating ONLY missing, duplicate, or format-mismatched slots."""
        lang_rule = (
            "Write ALL fields in natural, modern Arabic with pure Arabic labels (no English 'Slide 1'/'Scene 1')."
            if req.language == "ar"
            else "Write ALL fields in crisp, natural English."
        )
        system_prompt = (
            "You are AdVisor's Senior Social Media Strategist repairing specific missing or rejected slots in a weekly content plan.\n"
            "STRICT RULES:\n"
            "1. Generate ONLY the requested `slots_to_generate` (exact `slot_index` values).\n"
            "2. DO NOT repeat or paraphrase any angle or hook listed in `already_accepted_hooks_DO_NOT_REPEAT`.\n"
            "3. Strictly obey each slot's `format` (`static` = single image art direction ONLY with ZERO slide/scene labels; `reel` = video scenes with timestamps; `carousel` = slide-by-slide outline).\n"
            "4. NEVER copy-paste `user_strategic_note` verbatim.\n"
            f"5. {lang_rule}\n"
            "6. Return ONLY valid JSON: {\"posts\": [{\"slot_index\": ..., \"objective\": ..., \"hook_3s\": ..., \"visual_body\": ..., \"cta\": ..., \"caption\": ..., \"hashtags\": [...]}]}."
        )

        payload = {
            "platform": req.platform,
            "business_niche": req.business_niche,
            "campaign_goal": req.campaign_goal,
            "user_strategic_note": req.brand_brief or "",
            "already_accepted_hooks_DO_NOT_REPEAT": [
                {"slot_index": idx, "hook_3s": p["hook_3s"], "objective": p["objective"]}
                for idx, p in sorted(accepted_posts.items())
            ],
            "slots_to_generate": [
                {
                    "slot_index": slot["slot_index"],
                    "day_name": slot["day_name"],
                    "time_slot": slot["time_slot"],
                    "format": slot["format"],
                    "strategic_angle": slot["strategic_angle"],
                    "fix_reason": reason,
                }
                for slot, reason in defective_slots
            ],
        }
        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False, indent=2)},
        ]

    @staticmethod
    def _build_regenerate_prompt(
        post: ScheduledPost,
        plan: ContentPlan,
        language: str,
        instruction: Optional[str],
        sibling_hooks: Optional[List[str]] = None,
    ) -> List[Dict[str, str]]:
        lang_instruction = (
            "Write ALL fields in natural, punchy modern Arabic with pure Arabic format headings."
            if language == "ar"
            else "Write ALL fields in crisp, high-converting English."
        )
        format_rule = {
            "reel": "Format is REEL: write a scene-by-scene video script with timestamps (no slide labels).",
            "carousel": "Format is CAROUSEL: write a 5-6 slide outline (no video timestamps).",
            "static": "Format is STATIC: write a single-image visual art direction brief (ZERO slide labels or video timestamps).",
        }.get(post.format, "")
        system_prompt = (
            "You are AdVisor's Senior Social Media Strategist & Creative Director. "
            "Rewrite a single social media 4-part blueprint post based on the user's feedback. "
            "Return ONLY a valid JSON object with keys: objective, hook_3s, visual_body, cta, caption, hashtags (list of strings). "
            "NEVER copy-paste the raw user brief verbatim, NEVER duplicate any sibling post hook, and NEVER hallucinate performance numbers. "
            f"{format_rule} {lang_instruction}"
        )
        user_payload = {
            "platform": post.platform,
            "format": post.format,
            "day_name": DAY_NAMES[int(post.day_of_week) % 7],
            "time_slot": post.time_slot,
            "business_niche": plan.business_niche,
            "campaign_goal": plan.campaign_goal,
            "user_strategic_note": plan.brand_brief,
            "sibling_hooks_DO_NOT_REPEAT": sibling_hooks or [],
            "current_post": {
                "objective": post.objective,
                "hook_3s": post.hook_3s,
                "visual_body": post.visual_body,
                "cta": post.cta,
                "caption": post.caption,
                "hashtags": post.hashtags,
            },
            "user_instruction": instruction or "Refresh the angle with a sharper 3-second hook and clearer visual pacing.",
        }
        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False, indent=2)},
        ]

    @staticmethod
    def _extract_candidate_fields(item: Any) -> Optional[Dict[str, Any]]:
        """Extracts and cleans creative fields from an LLM JSON item (returns None if incomplete)."""
        if not isinstance(item, dict):
            return None

        def _text(key: str) -> str:
            val = item.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
            if isinstance(val, list):
                joined = "\n".join(str(x).strip() for x in val if str(x).strip())
                if joined:
                    return joined
            return ""

        objective = _text("objective")
        hook_3s = _text("hook_3s")
        visual_body = _text("visual_body")
        cta = _text("cta")
        caption = _text("caption")
        if not (objective and hook_3s and visual_body and cta and caption):
            return None

        raw_tags = item.get("hashtags")
        hashtags: List[str] = []
        if isinstance(raw_tags, list):
            for tag in raw_tags:
                t = str(tag).strip()
                if not t:
                    continue
                hashtags.append(t if t.startswith("#") else f"#{t}")
        elif isinstance(raw_tags, str) and raw_tags.strip():
            for tok in re.split(r"[\s,]+", raw_tags.strip()):
                if tok:
                    hashtags.append(tok if tok.startswith("#") else f"#{tok}")

        return {
            "objective": objective,
            "hook_3s": hook_3s,
            "visual_body": visual_body,
            "cta": cta,
            "caption": caption,
            "hashtags": hashtags[:10],
        }

    @classmethod
    def _map_raw_posts_to_slots(
        cls,
        raw_posts: List[Dict[str, Any]],
        target_slots: List[Dict[str, Any]],
    ) -> Dict[int, Dict[str, Any]]:
        """Maps LLM response items to exact slot_index keys without EVER duplicating one item across two slots."""
        valid_slot_ids = {s["slot_index"] for s in target_slots}
        mapped: Dict[int, Dict[str, Any]] = {}
        unassigned: List[Dict[str, Any]] = []

        for item in raw_posts:
            if not isinstance(item, dict):
                continue
            idx_val = item.get("slot_index")
            if isinstance(idx_val, str) and idx_val.isdigit():
                idx_val = int(idx_val)
            if isinstance(idx_val, int) and idx_val in valid_slot_ids and idx_val not in mapped:
                mapped[idx_val] = item
            else:
                unassigned.append(item)

        # Fill any still-unmatched target slots 1:1 from unassigned items (each used at most once)
        unassigned_iter = iter(unassigned)
        for slot in target_slots:
            sid = slot["slot_index"]
            if sid not in mapped:
                nxt = next(unassigned_iter, None)
                if nxt is not None:
                    mapped[sid] = nxt

        return mapped

    @classmethod
    def _validate_and_merge_candidates(
        cls,
        target_slots: List[Dict[str, Any]],
        mapped_raw: Dict[int, Dict[str, Any]],
        accepted: Dict[int, Dict[str, Any]],
        brand_brief: Optional[str],
        default_hashtags: List[str],
    ) -> List[Tuple[Dict[str, Any], str]]:
        """Validates candidates for completeness, format fidelity, brief non-echoing, and uniqueness."""
        defective: List[Tuple[Dict[str, Any], str]] = []

        for slot in target_slots:
            sid = slot["slot_index"]
            raw_item = mapped_raw.get(sid)
            if raw_item is None:
                defective.append((slot, f"Missing post for slot_index {sid}."))
                continue

            cleaned = cls._extract_candidate_fields(raw_item)
            if cleaned is None:
                defective.append((slot, f"Incomplete JSON fields for slot_index {sid}."))
                continue

            if not cleaned["hashtags"]:
                cleaned["hashtags"] = list(default_hashtags)

            # 1. Format fidelity check
            fmt_ok, fmt_err = _validate_format_fidelity(slot["format"], cleaned["visual_body"])
            if not fmt_ok:
                defective.append((slot, fmt_err or "Format mismatch."))
                continue

            # 2. Verbatim user-note copy-paste check
            if _copies_raw_brief_verbatim(cleaned["hook_3s"], brand_brief):
                defective.append(
                    (
                        slot,
                        "hook_3s copied the user's raw strategic note verbatim; transform intent into a natural hook.",
                    )
                )
                continue

            # 3. Uniqueness check against all already-accepted posts
            dup_reason: Optional[str] = None
            for other_idx, other in accepted.items():
                if other_idx == sid:
                    continue
                hook_sim = _text_similarity(cleaned["hook_3s"], other["hook_3s"])
                body_sim = _text_similarity(cleaned["visual_body"], other["visual_body"])
                if hook_sim >= 0.60 or body_sim >= 0.78:
                    dup_reason = (
                        f"Duplicate/near-duplicate of slot {other_idx} "
                        f"(hook_sim={hook_sim:.2f}, body_sim={body_sim:.2f}); write a completely distinct angle."
                    )
                    break

            if dup_reason:
                defective.append((slot, dup_reason))
                continue

            accepted[sid] = cleaned

        return defective

    @classmethod
    async def generate_weekly_plan(
        cls,
        request: ContentPlanGenerateRequest,
        db: Session,
        llm_client: OpenAICompatibleLLMClient,
    ) -> ContentPlanResponse:
        """Generates a 5–7 post weekly content plan via Groq (with validation & targeted repair) and persists to SQLite."""
        platform = request.platform
        business_niche = request.business_niche
        campaign_goal = request.campaign_goal
        audience_timezone = request.audience_timezone
        top_windows = list(request.top_windows)
        format_split = dict(request.format_split)
        feature_importance = dict(request.feature_importance_families)
        hook_rules = list(request.hook_rules)
        full_grid_rows: Optional[List[Dict[str, Any]]] = None

        if request.strategy_id:
            db_strategy = StrategyRepository.get_strategy_by_id(db, request.strategy_id)
            if db_strategy:
                if db_strategy.predictions:
                    full_grid_rows = [
                        {
                            "day_of_week": p.day_of_week,
                            "hour_local": p.hour_local,
                            "format": p.format,
                            "predicted_score": p.predicted_score,
                            "confidence_score": p.confidence_score,
                            "rank": p.rank,
                        }
                        for p in db_strategy.predictions
                    ]
                if not top_windows:
                    platform = db_strategy.platform
                    business_niche = db_strategy.business_niche
                    campaign_goal = db_strategy.campaign_goal
                    audience_timezone = db_strategy.audience_timezone
                    if db_strategy.payload:
                        format_split = db_strategy.payload.format_split_json or format_split
                        feature_importance = (
                            db_strategy.payload.family_importance_json or feature_importance
                        )
                        hook_rules = db_strategy.payload.hook_rules_json or hook_rules
                    top_preds = sorted(
                        [p for p in db_strategy.predictions if p.rank is not None],
                        key=lambda p: p.rank or 999,
                    )[:10]
                    top_windows = [
                        {
                            "rank": p.rank,
                            "day_of_week": p.day_of_week,
                            "hour_local": p.hour_local,
                            "format": p.format,
                            "predicted_score": p.predicted_score,
                            "confidence_score": p.confidence_score,
                            "lift_vs_grid_mean_pct": 15.0,
                        }
                        for p in top_preds
                    ]

        hydrated_req = request.model_copy(
            update={
                "platform": platform,
                "business_niche": business_niche,
                "campaign_goal": campaign_goal,
                "audience_timezone": audience_timezone,
                "top_windows": top_windows,
                "format_split": format_split,
                "feature_importance_families": feature_importance,
                "hook_rules": hook_rules,
            }
        )

        # 1. Deterministically compute chronologically ordered weekly slots with diverse ML peak hours
        slots = _build_deterministic_slots(
            top_windows=top_windows,
            format_split=format_split,
            num_posts=request.num_posts,
            audience_timezone=audience_timezone,
            campaign_goal=campaign_goal,
            language=request.language,
            full_grid_rows=full_grid_rows,
        )

        default_hashtags = (
            [f"#{business_niche}", f"#{platform}", "#محتوى_عربي", "#تسويق_رقمي"]
            if request.language == "ar"
            else [f"#{business_niche}", f"#{platform}", "#contentstrategy", "#socialgrowth"]
        )

        # 2. Call Groq LLM + strict validation + targeted repair loop (max 2 repair rounds)
        generation_source = "fallback"
        llm_model_used: Optional[str] = None
        accepted_by_slot: Dict[int, Dict[str, Any]] = {}
        defective_slots: List[Tuple[Dict[str, Any], str]] = []

        if llm_client.is_configured():
            messages = cls._build_weekly_prompt(hydrated_req, slots)
            try:
                completion = await llm_client.chat_completion(
                    messages=messages,
                    **cls._llm_call_kwargs(llm_client, temperature=0.7),
                )
                parsed = _extract_json_object(str(completion.get("content", "")))
                raw_posts = parsed.get("posts")
                if isinstance(raw_posts, list) and len(raw_posts) > 0:
                    generation_source = "groq"
                    llm_model_used = str(completion.get("model") or llm_client.model)
                    mapped = cls._map_raw_posts_to_slots(raw_posts, slots)
                    defective_slots = cls._validate_and_merge_candidates(
                        target_slots=slots,
                        mapped_raw=mapped,
                        accepted=accepted_by_slot,
                        brand_brief=request.brand_brief,
                        default_hashtags=default_hashtags,
                    )
                else:
                    logger.warning("Groq returned JSON without a non-empty 'posts' list.")
                    defective_slots = [(s, "No posts returned in initial call.") for s in slots]
            except (LLMClientError, ValueError, KeyError, TypeError) as exc:
                logger.warning(f"Groq content plan initial call failed ({exc}).")
                defective_slots = [(s, f"Initial generation failed: {exc}") for s in slots]

            # Targeted repair retries for ONLY missing, duplicate, or format-mismatched slots
            max_repair_rounds = 2
            for repair_round in range(1, max_repair_rounds + 1):
                if not defective_slots:
                    break
                logger.info(
                    f"Repair round {repair_round}: regenerating {len(defective_slots)} defective slot(s) "
                    f"({[s['slot_index'] for s, _ in defective_slots]})."
                )
                repair_messages = cls._build_repair_prompt(
                    req=hydrated_req,
                    defective_slots=defective_slots,
                    accepted_posts=accepted_by_slot,
                )
                try:
                    repair_completion = await llm_client.chat_completion(
                        messages=repair_messages,
                        **cls._llm_call_kwargs(llm_client, temperature=0.75),
                    )
                    repair_parsed = _extract_json_object(str(repair_completion.get("content", "")))
                    repair_raw = repair_parsed.get("posts")
                    if isinstance(repair_raw, list) and len(repair_raw) > 0:
                        generation_source = "groq"
                        llm_model_used = str(repair_completion.get("model") or llm_client.model)
                        target_only = [s for s, _ in defective_slots]
                        mapped_repair = cls._map_raw_posts_to_slots(repair_raw, target_only)
                        defective_slots = cls._validate_and_merge_candidates(
                            target_slots=target_only,
                            mapped_raw=mapped_repair,
                            accepted=accepted_by_slot,
                            brand_brief=request.brand_brief,
                            default_hashtags=default_hashtags,
                        )
                    else:
                        logger.warning(f"Repair round {repair_round} returned empty posts list.")
                except (LLMClientError, ValueError, KeyError, TypeError) as exc:
                    logger.warning(f"Repair round {repair_round} failed ({exc}).")
                    break

            if not accepted_by_slot:
                generation_source = "fallback"
                llm_model_used = None

        # 3. Persist ContentPlan + ScheduledPosts to SQLite
        plan = ContentPlan(
            plan_id=str(uuid.uuid4()),
            strategy_id=request.strategy_id,
            platform=platform,
            business_niche=business_niche,
            campaign_goal=campaign_goal,
            audience_timezone=audience_timezone,
            language=request.language,
            brand_brief=request.brand_brief,
            generation_source=generation_source,
            llm_model=llm_model_used,
            strategy_snapshot_json={
                "top_windows": top_windows[:10],
                "format_split": format_split,
                "feature_importance_families": feature_importance,
                "hook_rules": hook_rules[:5],
            },
        )
        db.add(plan)
        db.flush()

        for slot in slots:
            sid = slot["slot_index"]
            creative = accepted_by_slot.get(sid)
            if creative is None:
                creative = cls._fallback_post_creative(
                    slot=slot,
                    platform=platform,
                    business_niche=business_niche,
                    campaign_goal=campaign_goal,
                    language=request.language,
                    brand_brief=request.brand_brief,
                )

            post = ScheduledPost(
                id=str(uuid.uuid4()),
                plan_id=plan.plan_id,
                platform=platform,
                format=slot["format"],
                day_of_week=slot["day_of_week"],
                time_slot=slot["time_slot"],
                scheduled_at=slot["scheduled_at"],
                objective=creative["objective"],
                hook_3s=creative["hook_3s"],
                visual_body=creative["visual_body"],
                cta=creative["cta"],
                caption=creative["caption"],
                hashtags=creative["hashtags"],
                status="draft",
                ml_confidence_score=slot["ml_confidence_score"],
                rationale=slot["rationale"],
            )
            db.add(post)

        db.commit()
        db.refresh(plan)
        return _serialize_plan(plan)

    @classmethod
    def get_latest_plan(cls, db: Session) -> Optional[ContentPlanResponse]:
        """Returns the most recently created ContentPlan with its posts, or None."""
        plan = db.query(ContentPlan).order_by(ContentPlan.created_at.desc()).first()
        if not plan:
            return None
        return _serialize_plan(plan)

    @classmethod
    def update_post(
        cls,
        post_id: str,
        payload: PostUpdateRequest,
        db: Session,
    ) -> ScheduledPostResponse:
        """Applies inline edits to a single post and persists changes."""
        post = db.query(ScheduledPost).filter(ScheduledPost.id == post_id).first()
        if not post:
            raise NotFoundError(f"Post '{post_id}' not found.")

        updates = payload.model_dump(exclude_unset=True)
        content_fields = {"objective", "hook_3s", "visual_body", "cta", "caption", "hashtags"}
        edited_content = any(k in updates for k in content_fields)

        for field, value in updates.items():
            setattr(post, field, value)

        if ("day_of_week" in updates or "time_slot" in updates) and "scheduled_at" not in updates:
            tz_name = post.plan.audience_timezone if post.plan else "Africa/Cairo"
            post.scheduled_at = compute_next_scheduled_iso(
                int(post.day_of_week),
                str(post.time_slot),
                tz_name,
            )

        if edited_content and "status" not in updates and post.status == "draft":
            post.status = "edited"

        db.commit()
        db.refresh(post)
        return _serialize_post(post)

    @classmethod
    async def regenerate_post(
        cls,
        post_id: str,
        payload: PostRegenerateRequest,
        db: Session,
        llm_client: OpenAICompatibleLLMClient,
    ) -> ScheduledPostResponse:
        """Regenerates a single post using Groq (or fallback) without affecting sibling posts."""
        post = db.query(ScheduledPost).filter(ScheduledPost.id == post_id).first()
        if not post or not post.plan:
            raise NotFoundError(f"Post '{post_id}' not found.")

        plan = post.plan
        language = payload.language or plan.language or "en"
        sibling_hooks = [p.hook_3s for p in plan.posts if p.id != post.id]

        # Determine slot index for fallback variety
        sorted_siblings = sorted(plan.posts, key=lambda p: (p.day_of_week, p.time_slot))
        slot_index = next((i + 1 for i, p in enumerate(sorted_siblings) if p.id == post.id), 1)
        slot_ctx = {
            "slot_index": slot_index,
            "day_of_week": post.day_of_week,
            "day_name": DAY_NAMES[int(post.day_of_week) % 7],
            "time_slot": post.time_slot,
            "format": post.format,
        }
        fallback = cls._fallback_post_creative(
            slot=slot_ctx,
            platform=post.platform if post.platform in ("instagram", "tiktok") else plan.platform,
            business_niche=plan.business_niche,
            campaign_goal=plan.campaign_goal,
            language=language,
            brand_brief=plan.brand_brief,
            instruction=payload.instruction,
        )

        creative = fallback
        if llm_client.is_configured():
            messages = cls._build_regenerate_prompt(
                post=post,
                plan=plan,
                language=language,
                instruction=payload.instruction,
                sibling_hooks=sibling_hooks,
            )
            try:
                completion = await llm_client.chat_completion(
                    messages=messages,
                    **cls._llm_call_kwargs(llm_client, temperature=0.75),
                )
                parsed = _extract_json_object(str(completion.get("content", "")))
                cleaned = cls._extract_candidate_fields(parsed)
                if cleaned is not None:
                    fmt_ok, _ = _validate_format_fidelity(post.format, cleaned["visual_body"])
                    if fmt_ok:
                        if not cleaned["hashtags"]:
                            cleaned["hashtags"] = fallback["hashtags"]
                        creative = cleaned
            except (LLMClientError, ValueError, KeyError, TypeError) as exc:
                logger.warning(f"Single-post Groq regeneration failed ({exc}); using fallback.")

        post.objective = creative["objective"]
        post.hook_3s = creative["hook_3s"]
        post.visual_body = creative["visual_body"]
        post.cta = creative["cta"]
        post.caption = creative["caption"]
        post.hashtags = creative["hashtags"]
        if post.status in ("approved", "scheduled"):
            post.status = "edited"

        db.commit()
        db.refresh(post)
        return _serialize_post(post)

    @classmethod
    def schedule_to_calendar(
        cls,
        payload: CalendarScheduleRequest,
        db: Session,
    ) -> CalendarScheduleResponse:
        """Commits approved or selected posts into the Content Calendar & publishing queue."""
        plan: Optional[ContentPlan] = None
        if payload.plan_id:
            plan = db.query(ContentPlan).filter(ContentPlan.plan_id == payload.plan_id).first()
            if not plan:
                raise NotFoundError(f"Content plan '{payload.plan_id}' not found.")
        else:
            plan = db.query(ContentPlan).order_by(ContentPlan.created_at.desc()).first()
            if not plan:
                raise NotFoundError("No content plan found to schedule.")

        target_posts: List[ScheduledPost]
        if payload.post_ids:
            id_set = set(payload.post_ids)
            target_posts = [p for p in plan.posts if p.id in id_set]
        elif payload.approve_all:
            target_posts = list(plan.posts)
        else:
            target_posts = [
                p for p in plan.posts if p.status in ("approved", "scheduled", "published_queued")
            ]

        if not target_posts:
            raise ValidationError(
                "No approved or selected posts found to schedule. Approve at least one post or pass approve_all=true."
            )

        for post in target_posts:
            post.status = payload.queue_status

        db.commit()
        for post in target_posts:
            db.refresh(post)

        sorted_posts = sorted(target_posts, key=lambda p: (p.day_of_week, p.time_slot))
        return CalendarScheduleResponse(
            plan_id=plan.plan_id,
            scheduled_count=len(sorted_posts),
            posts=[_serialize_post(p) for p in sorted_posts],
        )

    @classmethod
    def get_calendar_posts(
        cls,
        db: Session,
        plan_id: Optional[str] = None,
    ) -> CalendarPostsResponse:
        """Returns posts committed to the calendar (scheduled or published_queued)."""
        query = db.query(ScheduledPost).filter(
            ScheduledPost.status.in_(["scheduled", "published_queued"])
        )
        active_plan_id = plan_id
        if plan_id:
            query = query.filter(ScheduledPost.plan_id == plan_id)
        else:
            latest_plan = db.query(ContentPlan).order_by(ContentPlan.created_at.desc()).first()
            if latest_plan:
                active_plan_id = latest_plan.plan_id
                query = query.filter(ScheduledPost.plan_id == latest_plan.plan_id)

        posts = query.order_by(ScheduledPost.day_of_week.asc(), ScheduledPost.time_slot.asc()).all()
        return CalendarPostsResponse(
            plan_id=active_plan_id,
            total=len(posts),
            posts=[_serialize_post(p) for p in posts],
        )

    @classmethod
    def get_automation_queue(
        cls,
        db: Session,
        plan_id: Optional[str] = None,
    ) -> AutomationQueueResponse:
        """Builds the multi-platform publishing queue JSON expanding cross-posted (`both`) items."""
        cal = cls.get_calendar_posts(db=db, plan_id=plan_id)
        queue_items: List[AutomationQueueItem] = []
        platforms_seen = set()

        for post in cal.posts:
            targets: List[str] = (
                ["instagram", "tiktok"] if post.platform == "both" else [post.platform]
            )
            for target in targets:
                if target not in ("instagram", "tiktok"):
                    continue
                platforms_seen.add(target)
                queue_items.append(
                    AutomationQueueItem(
                        queue_item_id=f"{post.id}:{target}",
                        post_id=post.id,
                        plan_id=post.plan_id,
                        target_platform=target,  # type: ignore[arg-type]
                        cross_posted=(post.platform == "both"),
                        format=post.format,
                        day_of_week=post.day_of_week,
                        day_name=post.day_name,
                        time_slot=post.time_slot,
                        scheduled_at=post.scheduled_at,
                        status=post.status,
                        ml_confidence_score=post.ml_confidence_score,
                        rationale=post.rationale,
                        blueprint={
                            "objective": post.objective,
                            "hook_3s": post.hook_3s,
                            "visual_body": post.visual_body,
                            "cta": post.cta,
                            "caption": post.caption,
                            "hashtags": post.hashtags,
                        },
                    )
                )

        return AutomationQueueResponse(
            generated_at=datetime.now(timezone.utc).isoformat(),
            plan_id=cal.plan_id,
            total_queued=len(queue_items),
            platforms=sorted(platforms_seen),
            queue=queue_items,
        )
