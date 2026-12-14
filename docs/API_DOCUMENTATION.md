# AdVisor: Backend API Documentation (`docs/API_DOCUMENTATION.md`)

All AdVisor backend endpoints are implemented in FastAPI (`backend/app/main.py`) and mounted under the `/api/v1` prefix.

## Interactive OpenAPI & Swagger Documentation

When the backend is running locally (`http://localhost:8000`):
- **Swagger UI:** `http://localhost:8000/api/v1/docs`
- **ReDoc:** `http://localhost:8000/api/v1/redoc`
- **OpenAPI JSON Schema:** `http://localhost:8000/api/v1/openapi.json`

## Common Conventions, Headers & Error Envelopes

### Tracing Headers
Every HTTP response includes:
- `X-Request-ID`: Correlation UUID (echoes incoming `X-Request-ID` header if supplied, otherwise auto-generated).
- `X-Process-Time-Ms`: Server-side processing duration in milliseconds.

### Uniform Error Format
All `4xx` and `5xx` errors return a consistent JSON envelope:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Input validation failed for request payload.",
    "details": []
  }
}
```

| HTTP Status | Error Code | When Returned |
| :---: | :--- | :--- |
| `404` | `HTTP_404` | Requested `strategy_id`, `post_id`, `plan_id`, `blueprint_id`, or `schedule_id` does not exist. |
| `422` | `VALIDATION_ERROR` / `HTTP_422` | Invalid request body, invalid IANA timezone, `min_format_share < 0.10`, missing `Idempotency-Key`, or invalid date/time format. |
| `500` | `HTTP_500` | Unexpected ML inference, database, or service runtime error. |

---

## Complete Endpoint Index

| Group | Method | Path | Summary |
| :--- | :---: | :--- | :--- |
| **Health & Telemetry** | `GET` | `/api/v1/health` | Database, application, and LLM configuration readiness probe |
| **Health & Telemetry** | `GET` | `/api/v1/model-info` | Active LightGBM artifact version, schema hash, provenance, and CV metrics |
| **LLM Gateway** | `GET` | `/api/v1/llm/status` | Live connectivity check (`GET /models`) against configured OpenAI-compatible gateway |
| **Strategy (ML)** | `POST` | `/api/v1/strategy/recommend` | Score 504-slot LightGBM grid, optimize format mix, TreeSHAP, and persist |
| **Strategy (ML)** | `GET` | `/api/v1/strategy/{strategy_id}` | Retrieve a persisted strategy recommendation |
| **Strategy (ML)** | `GET` | `/api/v1/strategy/{strategy_id}/grid` | Retrieve all 504 evaluated candidate slots for a strategy |
| **AI Content Director** | `POST` | `/api/v1/content-plan/generate` | Generate and persist a 5 to 7 post bilingual weekly 4-part content plan |
| **AI Content Director** | `GET` | `/api/v1/content-plan/latest` | Retrieve the most recently persisted weekly content plan |
| **AI Content Director** | `PATCH` | `/api/v1/content-plan/posts/{post_id}` | Inline edit a post's blueprint, platform, format, time slot, or status |
| **AI Content Director** | `POST` | `/api/v1/content-plan/posts/{post_id}/regenerate` | Regenerate one post via LLM with custom feedback while preserving sibling posts |
| **Calendar & Queue** | `POST` | `/api/v1/calendar/schedule` | Commit approved or selected content plan posts into the Content Calendar |
| **Calendar & Queue** | `GET` | `/api/v1/calendar/posts` | List all posts scheduled or queued in the Content Calendar |
| **Calendar & Queue** | `GET` | `/api/v1/automation/queue` | Export multi-platform publishing queue (`schema_version: "2.0-publishing-queue"`) |
| **Headless Blueprint** | `POST` | `/api/v1/blueprint/generate` | Generate a single-slot blueprint guarded by `numeric_guard` and LightGBM rescoring |
| **Headless Blueprint** | `GET` | `/api/v1/blueprint/{blueprint_id}` | Retrieve a persisted headless blueprint |
| **Headless Scheduler** | `POST` | `/api/v1/scheduler/plan` | Deterministic slot allocation with min-gap and format rotation constraints |
| **Headless Scheduler** | `GET` | `/api/v1/scheduler/{schedule_id}` | Retrieve a persisted headless schedule and its allocated slots |
| **Headless Scheduler** | `GET` | `/api/v1/scheduler/{schedule_id}/export.ics` | Download RFC-5545 iCalendar (`.ics`) file |
| **Feedback & Residuals** | `POST` | `/api/v1/feedback/log-actuals` | Idempotent logging of post-publication metrics and residual calculation |
| **Feedback & Residuals** | `GET` | `/api/v1/feedback/strategy/{strategy_id}/residuals` | Retrieve persisted residuals and P10-P90 interval coverage for a strategy |

---

## 1. Health & Telemetry (`backend/app/api/v1/health.py`)

### `GET /api/v1/health`
Executes `SELECT 1` against the configured SQLAlchemy database and reports whether an LLM gateway is configured.

**Response (`200 OK`):**
```json
{
  "status": "ok",
  "timestamp": "2026-12-15T01:00:00+00:00",
  "database": "connected",
  "llm_ready": true
}
```
- `status`: `"ok"` when `database == "connected"`, otherwise `"degraded"`.

### `GET /api/v1/model-info`
Returns metadata from the active versioned LightGBM artifact bundle loaded at startup.

**Response (`200 OK`):**
```json
{
  "model_version": "v20261101_220213_3ff3cb",
  "feature_schema_hash": "8a4f2c...",
  "candidate_grid_size": 504,
  "data_provenance": {
    "training_rows_total": 12450,
    "observed_share": 0.54,
    "calibrated_share": 0.46,
    "tiers_used": ["A", "B", "C"]
  },
  "evaluation_metrics": {},
  "objectives_registered": [
    "reach_discovery",
    "engagement_saves",
    "audience_loyalty"
  ]
}
```

---

## 2. LLM Gateway (`backend/app/api/v1/llm.py`)

### `GET /api/v1/llm/status`
Probes `GET {LLM_BASE_URL}/models` to verify external LLM gateway reachability.

**Response (`200 OK`):**
```json
{
  "configured": true,
  "reachable": true,
  "base_url": "https://api.groq.com/openai/v1",
  "model": "llama-3.3-70b-versatile",
  "error": null
}
```

---

## 3. Deterministic Strategy Optimizer (`backend/app/api/v1/strategy.py`)

### `POST /api/v1/strategy/recommend`
Evaluates all 504 weekly `(day_of_week, hour_local, format)` slots via the goal-specific LightGBM ensemble (`K=10` bags + P10/P90 quantile heads), computes a constrained format mix (`floor >= 0.10`, `sum = 1.0`), calculates normalized TreeSHAP feature-family importances and CI-gated hook rules, and persists the full 504-slot grid to the database.

**Optional Headers:** `X-Request-ID`

**Request Body (`StrategyRecommendRequest`):**
```json
{
  "platform": "instagram",
  "business_niche": "ecommerce",
  "campaign_goal": "engagement_saves",
  "follower_count": 12500,
  "audience_timezone": "Africa/Cairo",
  "top_k_windows": 5,
  "min_format_share": 0.10,
  "draft_caption": null
}
```

**Field Constraints:**
- `platform` *(required)*: `"instagram"` | `"tiktok"`
- `business_niche` *(required)*: `"ecommerce"` | `"retail_ecommerce"` | `"b2b_saas"` | `"fitness"` | `"creators"`
- `campaign_goal` *(required)*: `"reach_discovery"` | `"engagement_saves"` | `"audience_loyalty"`
- `follower_count` *(optional, int >= 0)*: Cold-start prior `10000` is used when `null`/omitted.
- `audience_timezone` *(optional, default `"Africa/Cairo"`)*: Valid IANA timezone string.
- `top_k_windows` *(optional, default `5`, range `1..10`)*.
- `min_format_share` *(optional, default `0.10`, range `0.10..0.30`)*. Values `< 0.10` return `422`.
- `draft_caption` *(optional, max `2200` chars)*.

**Response (`200 OK`, `StrategyRecommendResponse`):**
```json
{
  "strategy_id": "c7e3a210-4b2e-4f12-9a10-2e3f4a5b6c7d",
  "inputs_echo": {
    "platform": "instagram",
    "business_niche": "ecommerce",
    "campaign_goal": "engagement_saves",
    "follower_count": 12500,
    "audience_timezone": "Africa/Cairo"
  },
  "objective": {
    "campaign_goal": "engagement_saves",
    "target_name": "S_save"
  },
  "optimal_windows": [
    {
      "rank": 1,
      "day_of_week": 3,
      "day_name": "Thursday",
      "hour_local": 20,
      "hour_utc": 18,
      "recommended_format": "carousel",
      "predicted_score": 0.84,
      "score_p10": 0.65,
      "score_p90": 0.96,
      "confidence_score": 0.82,
      "lift_vs_grid_mean_pct": 38.5
    }
  ],
  "format_split": {
    "reel": 0.45,
    "carousel": 0.40,
    "static": 0.15,
    "floor_applied": 0.10,
    "sums_to_one": true,
    "per_format_mean_score": {
      "reel": 0.62,
      "carousel": 0.59,
      "static": 0.34
    }
  },
  "feature_family_importance": {
    "method": "TreeSHAP mean |value|, normalized",
    "timing": 0.38,
    "format": 0.28,
    "hook": 0.18,
    "hashtags": 0.05,
    "niche": 0.11
  },
  "hook_rules": [
    {
      "rule_id": "rule_hook_has_number",
      "feature": "hook_has_number",
      "condition": "hook_has_number == 1",
      "direction": "positive",
      "mean_shap_effect": 0.12,
      "ci95": [0.05, 0.19],
      "n_support": 1240,
      "text": "Include a concrete number in your opening hook."
    }
  ],
  "data_provenance": {
    "training_rows_total": 12450,
    "observed_share": 0.54,
    "calibrated_share": 0.46,
    "tiers_used": ["A", "B", "C"],
    "saves_source_for_this_request": "mixed"
  },
  "warnings": [],
  "meta": {
    "request_id": "req-uuid",
    "model_version": "v20261101_220213_3ff3cb",
    "feature_schema_hash": "8a4f2c...",
    "generated_at": "2026-12-15T01:00:00+00:00"
  }
}
```
**Errors:** `422` (invalid inputs/timezone/floor), `500` (inference failure).

### `GET /api/v1/strategy/{strategy_id}`
Retrieves a previously persisted strategy record and its serialized `format_split`, `feature_family_importance`, `hook_rules`, and `data_provenance`.
- **Errors:** `404` if `strategy_id` is not found.

### `GET /api/v1/strategy/{strategy_id}/grid`
Retrieves all `504` persisted candidate predictions (`candidates[]`) used by the interactive 7x24 heatmap and closed-loop residual evaluation.

**Response (`200 OK`):**
```json
{
  "strategy_id": "c7e3a210-4b2e-4f12-9a10-2e3f4a5b6c7d",
  "total_candidates": 504,
  "candidates": [
    {
      "day_of_week": 3,
      "hour_local": 20,
      "format": "carousel",
      "predicted_score": 0.84,
      "score_p10": 0.65,
      "score_p90": 0.96,
      "confidence_score": 0.82,
      "rank": 1
    }
  ]
}
```
- **Errors:** `404` if `strategy_id` is not found.

---

## 4. AI Content Director (`backend/app/api/v1/content_plan.py`)

### `POST /api/v1/content-plan/generate`
Fuses ML strategy slots and format quotas with an optional `brand_brief` to generate and persist `5` to `7` unique bilingual 4-part blueprints via Groq/OpenAI-compatible LLM (with format fidelity checks, uniqueness validation, targeted slot repair, and automatic offline fallback).

**Request Body (`ContentPlanGenerateRequest`):**
```json
{
  "strategy_id": "c7e3a210-4b2e-4f12-9a10-2e3f4a5b6c7d",
  "platform": "instagram",
  "business_niche": "ecommerce",
  "campaign_goal": "engagement_saves",
  "audience_timezone": "Africa/Cairo",
  "brand_brief": "Minimalist skincare brand launching our summer hydration kit.",
  "language": "en",
  "num_posts": 6
}
```
- `brand_brief`: optional, max `1500` chars.
- `language`: `"en"` | `"ar"` (default `"en"`).
- `num_posts`: integer `5..7` (default `6`).

**Response (`200 OK`, `ContentPlanResponse`):**
```json
{
  "plan_id": "plan-uuid",
  "strategy_id": "c7e3a210-4b2e-4f12-9a10-2e3f4a5b6c7d",
  "platform": "instagram",
  "business_niche": "ecommerce",
  "campaign_goal": "engagement_saves",
  "audience_timezone": "Africa/Cairo",
  "language": "en",
  "brand_brief": "Minimalist skincare brand launching our summer hydration kit.",
  "generation_source": "groq",
  "llm_model": "llama-3.3-70b-versatile",
  "created_at": "2026-12-15T01:02:00+00:00",
  "updated_at": "2026-12-15T01:02:00+00:00",
  "posts": [
    {
      "id": "post-uuid",
      "plan_id": "plan-uuid",
      "platform": "instagram",
      "format": "carousel",
      "day_of_week": 3,
      "day_name": "Thursday",
      "time_slot": "20:00",
      "scheduled_at": "2026-12-17T20:00:00+02:00",
      "objective": "Drive saves with a 3-step summer hydration checklist.",
      "hook_3s": "3 hydration mistakes drying out your skin before noon",
      "visual_body": "Slide 1: Cover headline\nSlide 2: Mistake #1\nSlide 3: Mistake #2\nSlide 4: Simple routine fix",
      "cta": "Save this checklist before your next morning routine.",
      "caption": "Hot weather dehydrates skin faster than you think...",
      "hashtags": ["#skincare", "#hydration", "#summerroutine"],
      "status": "draft",
      "ml_confidence_score": 0.82,
      "rationale": "Peak Thursday 8 PM carousel slot for saves."
    }
  ]
}
```

### `GET /api/v1/content-plan/latest`
Returns the latest persisted `ContentPlanResponse`, or `null` if no plan has been created yet.

### `PATCH /api/v1/content-plan/posts/{post_id}`
Applies partial inline updates to a single post inside a content plan or calendar.

**Request Body (`PostUpdateRequest`, all fields optional):**
```json
{
  "platform": "both",
  "format": "reel",
  "day_of_week": 4,
  "time_slot": "19:00",
  "objective": "Updated post objective",
  "hook_3s": "Updated 3-second hook",
  "visual_body": "Updated script or slide outline",
  "cta": "Save this post for later",
  "caption": "Updated full caption copy",
  "hashtags": ["skincare", "#glow"],
  "status": "approved"
}
```
- `platform`: `"instagram"` | `"tiktok"` | `"both"`
- `format`: `"reel"` | `"carousel"` | `"static"`
- `day_of_week`: `0..6` (`0=Monday` .. `6=Sunday`)
- `time_slot`: regex `^([01]\d|2[0-3]):[0-5]\d$`
- `status`: `"draft"` | `"edited"` | `"approved"` | `"scheduled"` | `"published_queued"`
- `hashtags`: automatically strips whitespace and prepends `#` when missing.
- **Response (`200 OK`):** Updated `ScheduledPostResponse`.
- **Errors:** `404` (unknown `post_id`), `422` (validation error).

### `POST /api/v1/content-plan/posts/{post_id}/regenerate`
Regenerates a single post via LLM using optional custom feedback while passing sibling hooks as a do-not-repeat list so sibling posts remain untouched.

**Request Body (`PostRegenerateRequest`, optional):**
```json
{
  "instruction": "Make the hook punchier and mention sensitive skin.",
  "language": "en"
}
```
- `instruction`: optional, max `600` chars.
- `language`: optional `"en"` | `"ar"`.
- **Response (`200 OK`):** Updated `ScheduledPostResponse`.
- **Errors:** `404` (unknown `post_id`), `422` (validation error).

---

## 5. Content Calendar & Multi-Platform Queue (`backend/app/api/v1/calendar.py`)

### `POST /api/v1/calendar/schedule`
Commits approved or explicitly selected posts into the Content Calendar.

**Request Body (`CalendarScheduleRequest`):**
```json
{
  "plan_id": "plan-uuid",
  "post_ids": null,
  "approve_all": true,
  "queue_status": "scheduled"
}
```
- `queue_status`: `"scheduled"` | `"published_queued"` (default `"scheduled"`).

**Response (`200 OK`, `CalendarScheduleResponse`):**
```json
{
  "plan_id": "plan-uuid",
  "scheduled_count": 6,
  "posts": []
}
```
- **Errors:** `404` (plan not found), `422` (no eligible posts selected).

### `GET /api/v1/calendar/posts`
Lists all posts currently scheduled or queued in the Content Calendar.
- **Query Params:** `plan_id` *(optional)* filters results to a specific content plan.

**Response (`200 OK`, `CalendarPostsResponse`):**
```json
{
  "plan_id": null,
  "total": 6,
  "posts": []
}
```

### `GET /api/v1/automation/queue`
Exports the structured multi-platform publishing queue (`schema_version: "2.0-publishing-queue"`). Posts with `platform: "both"` expand into two platform-targeted jobs (`instagram` and `tiktok`) with `cross_posted: true`.
- **Query Params:** `plan_id` *(optional)*.

**Response (`200 OK`, `AutomationQueueResponse`):**
```json
{
  "schema_version": "2.0-publishing-queue",
  "generated_at": "2026-12-15T01:05:00+00:00",
  "plan_id": "plan-uuid",
  "total_queued": 7,
  "platforms": ["instagram", "tiktok"],
  "queue": [
    {
      "queue_item_id": "queue-uuid",
      "post_id": "post-uuid",
      "plan_id": "plan-uuid",
      "target_platform": "instagram",
      "cross_posted": true,
      "format": "reel",
      "day_of_week": 3,
      "day_name": "Thursday",
      "time_slot": "20:00",
      "scheduled_at": "2026-12-17T20:00:00+02:00",
      "status": "scheduled",
      "ml_confidence_score": 0.82,
      "rationale": "Peak Thursday 8 PM slot.",
      "blueprint": {
        "objective": "...",
        "hook_3s": "...",
        "visual_body": "...",
        "cta": "...",
        "caption": "...",
        "hashtags": ["#skincare"]
      }
    }
  ]
}
```

---

## 6. Headless Blueprint Service (`backend/app/api/v1/blueprint.py`)

### `POST /api/v1/blueprint/generate`
Generates a single-slot structured blueprint with strict `numeric_guard` hallucination rejection (Principle P1), hook conformance validation, automatic fallback after retries, and deterministic LightGBM rescoring (`ml_rescore`).

**Request Body (`BlueprintGenerateRequest`):**
```json
{
  "strategy_id": "c7e3a210-4b2e-4f12-9a10-2e3f4a5b6c7d",
  "slot": {
    "day_of_week": 3,
    "hour_local": 20,
    "format": "carousel"
  },
  "topic": "3 morning skincare habits for dry weather",
  "offer_or_product": "Summer Hydration Kit",
  "language": "en",
  "tone": "educational"
}
```
- `topic`: `3..280` chars.
- `tone`: `"educational"` | `"inspirational"` | `"playful"` | `"direct"` | `"premium"`.

**Response (`200 OK`, `BlueprintGenerateResponse`):** Includes `blueprint_id`, `strategy_id`, `format`, `goal`, `blueprint` (`post_objective`, `hook_3s`, `visual_body_pacing`, `cta`, `caption`, `hashtags`), `ml_rescore` (`draft_predicted_score`, `baseline_predicted_score`, `beats_baseline`), `validation` (`numeric_guard_passed`, `hook_rules_passed`, `hook_rules_failed`, `cta_type_matches_goal`, `attempts`, `used_fallback_template`), and `meta`.
- **Errors:** `404` (strategy not found), `422` (validation error), `500` (generation failure).

### `GET /api/v1/blueprint/{blueprint_id}`
Retrieves a persisted headless blueprint record by UUID.
- **Errors:** `404` if not found.

---

## 7. Headless Deterministic Scheduler (`backend/app/api/v1/scheduler.py`)

### `POST /api/v1/scheduler/plan`
Deterministically allocates weekly (`1` week) or monthly (`4` weeks) publishing slots using largest-remainder format quotas, `min_gap_hours`, `max_posts_per_day`, `blackout_dates`, and `allowed_days`.

**Request Body (`SchedulePlanRequest`):**
```json
{
  "strategy_id": "c7e3a210-4b2e-4f12-9a10-2e3f4a5b6c7d",
  "horizon": "weekly",
  "start_date": "2026-12-21",
  "posts_per_week": 5,
  "blueprint_ids": [],
  "constraints": {
    "min_gap_hours": 12,
    "max_posts_per_day": 1,
    "blackout_dates": [],
    "allowed_days": [0, 1, 2, 3, 4, 5, 6]
  }
}
```

**Response (`200 OK`, `SchedulePlanResponse`):** Includes `schedule_id`, `strategy_id`, `horizon`, `timezone`, `slots[]` (local and UTC ISO timestamps), `summary` (`total_slots`, `target_split`, `achieved_split`, `split_max_abs_error`), `unfilled_slots[]`, `export` (`ics_url`), `publishing` (`mode: "manual_export"`, `auto_publish_enabled: false`), and `meta`.
- **Errors:** `404` (strategy not found), `422` (invalid date or constraints), `500` (runtime error).

### `GET /api/v1/scheduler/{schedule_id}`
Retrieves a persisted schedule and all allocated slots.
- **Errors:** `404` if not found.

### `GET /api/v1/scheduler/{schedule_id}/export.ics`
Returns a downloadable RFC-5545 iCalendar file (`Content-Type: text/calendar`, `Content-Disposition: attachment; filename=schedule_{schedule_id}.ics`) compatible with Google Calendar and Apple Calendar.
- **Errors:** `404` if `schedule_id` is not found.

---

## 8. Closed-Loop Feedback & Residuals (`backend/app/api/v1/feedback.py`)

### `POST /api/v1/feedback/log-actuals`
Logs observed post-publication metrics, recomputes exact target scores (`S_reach`, `S_save`, `S_loyalty`), calculates normalized prediction residuals, checks whether actual performance fell within `[P10, P90]`, and enforces idempotency via the required `Idempotency-Key` header (Principle P6).

**Required Header:** `Idempotency-Key: <unique-client-uuid>`

**Request Body (`FeedbackLogRequest`):**
```json
{
  "strategy_id": "c7e3a210-4b2e-4f12-9a10-2e3f4a5b6c7d",
  "slot_id": "slot-uuid",
  "blueprint_id": null,
  "platform": "instagram",
  "published_at": "2026-12-10T18:00:00Z",
  "actuals": {
    "follower_count_at_publish": 12500,
    "reach": 8400,
    "views": 9100,
    "likes": 620,
    "comments": 48,
    "shares": 35,
    "saves": 140
  },
  "actuals_source": "manual",
  "observed_at": "2026-12-13T18:00:00Z"
}
```

**Response (`200 OK`, `FeedbackLogResponse`):** Returns `feedback_id`, `strategy_id`, `maturity_hours`, `actual_scores`, `predicted_scores`, `residuals` (`actual_normalized`, `predicted_normalized`, `residual`, `within_p10_p90`), `account_rollup` (`n_logged_posts`, `mean_residual`, `residual_std`), `training_eligibility` (`eligible_for_phase4_residual_learning`, `reasons`), and `meta`.
- **Errors:** `404` (strategy/slot not found), `422` (missing/empty `Idempotency-Key` or invalid timestamps), `500` (logging failure).

### `GET /api/v1/feedback/strategy/{strategy_id}/residuals`
Retrieves all logged residuals and `within_p10_p90` interval checks for a given `strategy_id`.

**Response (`200 OK`):**
```json
{
  "strategy_id": "c7e3a210-4b2e-4f12-9a10-2e3f4a5b6c7d",
  "n_residuals": 1,
  "residuals": [
    {
      "residual_id": "res-uuid",
      "feedback_id": "fb-uuid",
      "objective": "S_save",
      "actual_normalized": 0.91,
      "predicted_normalized": 0.84,
      "residual": 0.07,
      "within_p10_p90": true
    }
  ]
}
```
