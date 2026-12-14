# Backend API Reference (`docs/API_REFERENCE.md`)

All backend routes are served by FastAPI (`backend/app/main.py`) under the `/api/v1` prefix. Interactive OpenAPI documentation is available locally at:

- **Swagger UI:** `http://localhost:8000/api/v1/docs`
- **ReDoc:** `http://localhost:8000/api/v1/redoc`
- **OpenAPI JSON:** `http://localhost:8000/api/v1/openapi.json`

Every response includes `X-Request-ID` and `X-Process-Time-Ms` tracing headers. Validation errors return HTTP `422` and structured errors use `{ "error": { "code": "...", "message": "...", "details": ... } }`.

---

## Endpoint Summary

| Group | Method | Endpoint | Purpose |
|:---|:---:|:---|:---|
| **Health & Telemetry** | `GET` | `/api/v1/health` | Database, application, and LLM gateway readiness probe |
| **Health & Telemetry** | `GET` | `/api/v1/model-info` | Active ML artifact version, schema hash, provenance, and CV metrics |
| **LLM Gateway** | `GET` | `/api/v1/llm/status` | Live connectivity check (`GET /models`) against configured Groq/OpenAI gateway |
| **ML Strategy** | `POST` | `/api/v1/strategy/recommend` | Evaluate 504-slot LightGBM grid, optimize format split, TreeSHAP, and persist |
| **ML Strategy** | `GET` | `/api/v1/strategy/{strategy_id}` | Fetch a previously persisted strategy recommendation |
| **ML Strategy** | `GET` | `/api/v1/strategy/{strategy_id}/grid` | Fetch all 504 evaluated candidate slots for a strategy |
| **AI Content Director** | `POST` | `/api/v1/content-plan/generate` | Generate & persist a 5–7 post EN/AR weekly 4-part content plan |
| **AI Content Director** | `GET` | `/api/v1/content-plan/latest` | Retrieve the most recent persisted weekly content plan |
| **AI Content Director** | `PATCH` | `/api/v1/content-plan/posts/{post_id}` | Inline edit a single post's blueprint, platform, format, slot, or status |
| **AI Content Director** | `POST` | `/api/v1/content-plan/posts/{post_id}/regenerate` | Regenerate one post via LLM with custom feedback without affecting siblings |
| **Calendar & Queue** | `POST` | `/api/v1/calendar/schedule` | Commit approved/selected posts into the Content Calendar |
| **Calendar & Queue** | `GET` | `/api/v1/calendar/posts` | List all posts currently scheduled or queued in the Calendar |
| **Calendar & Queue** | `GET` | `/api/v1/automation/queue` | Export structured multi-platform publishing queue (`schema_version: 2.0-publishing-queue`) |
| **Headless Services** | `POST` | `/api/v1/blueprint/generate` | Single-slot blueprint with `numeric_guard` hallucination rejection |
| **Headless Services** | `GET` | `/api/v1/blueprint/{blueprint_id}` | Retrieve persisted headless blueprint |
| **Headless Services** | `POST` | `/api/v1/scheduler/plan` | Deterministic slot scheduler with min-gap & format rotation |
| **Headless Services** | `GET` | `/api/v1/scheduler/{schedule_id}` | Retrieve persisted headless schedule |
| **Headless Services** | `GET` | `/api/v1/scheduler/{schedule_id}/export.ics` | Download RFC-5545 iCalendar (`.ics`) file |
| **Headless Services** | `POST` | `/api/v1/feedback/log-actuals` | Idempotent (`Idempotency-Key`) logging of real post metrics & residuals |
| **Headless Services** | `GET` | `/api/v1/feedback/strategy/{strategy_id}/residuals` | Retrieve logged residuals and $P_{10}\text{–}P_{90}$ coverage history |

---

## Detailed Endpoint Reference

### 1. Health & Telemetry

#### `GET /api/v1/health`
Verifies SQLite/PostgreSQL connectivity (`SELECT 1`) and whether `LLM_ENABLED` + `LLM_BASE_URL` are configured.

```bash
curl http://localhost:8000/api/v1/health
```

**Response (`200 OK`):**
```json
{
  "status": "ok",
  "timestamp": "2026-12-14T18:00:00+00:00",
  "database": "connected",
  "llm_ready": true
}
```

#### `GET /api/v1/model-info`
Returns active LightGBM artifact metadata (`model_version`, `feature_schema_hash`, `candidate_grid_size: 504`, `data_provenance`, `evaluation_metrics`, and registered objectives).

```bash
curl http://localhost:8000/api/v1/model-info
```

---

### 2. LLM Gateway Status

#### `GET /api/v1/llm/status`
Probes `GET {LLM_BASE_URL}/models` with a 5-second timeout to verify live Groq / OpenAI-compatible gateway reachability.

```bash
curl http://localhost:8000/api/v1/llm/status
```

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

### 3. Deterministic Strategy Optimizer (LightGBM)

#### `POST /api/v1/strategy/recommend`
Evaluates all 504 `(day, hour, format)` slots via the objective-specific LightGBM ensemble, optimizes constrained format shares ($\ge 0.10$ floor, sum `1.0`), computes TreeSHAP feature-family weights and CI-gated hook rules, and persists the full 504-slot grid.

**Request Body (`StrategyRecommendRequest`):**
- `platform` *(required)*: `"instagram"` | `"tiktok"`
- `business_niche` *(required)*: `"ecommerce"` | `"b2b_saas"` | `"fitness"` | `"creators"`
- `campaign_goal` *(required)*: `"reach_discovery"` | `"engagement_saves"` | `"audience_loyalty"`
- `follower_count` *(optional, int $\ge 0$)*: Defaults to cold-start prior `10000` if omitted/null
- `audience_timezone` *(optional, IANA string)*: Defaults to `"Africa/Cairo"`
- `top_k_windows` *(optional, int `1..10`)*: Defaults to `5`
- `min_format_share` *(optional, float `0.10..0.30`)*: Defaults to `0.10` (values `< 0.10` return `422`)
- `draft_caption` *(optional, max `2200` chars)*: Optional caption used to compute hook features instead of niche medians

```bash
curl -X POST http://localhost:8000/api/v1/strategy/recommend \
  -H "Content-Type: application/json" \
  -d '{
    "platform": "instagram",
    "business_niche": "ecommerce",
    "campaign_goal": "engagement_saves",
    "follower_count": 12500,
    "audience_timezone": "Africa/Cairo",
    "top_k_windows": 5,
    "min_format_share": 0.10
  }'
```

**Response Summary (`200 OK`):** Returns `strategy_id`, `inputs_echo`, `objective`, `optimal_windows` (ranked `1..k` with `predicted_score`, `score_p10`, `score_p90`, `confidence_score`, `lift_vs_grid_mean_pct`), `format_split` (`reel`, `carousel`, `static`, `floor_applied`, `sums_to_one`), `feature_family_importance` (`timing`, `format`, `hook`, `hashtags`, `niche`), `hook_rules`, `data_provenance`, `warnings`, and `meta`.

#### `GET /api/v1/strategy/{strategy_id}` & `GET /api/v1/strategy/{strategy_id}/grid`
Retrieves the persisted strategy summary or all `504` evaluated candidate rows (`candidates[]`) used to render the 7×24 interactive heatmap and support closed-loop residual tracking.

```bash
curl http://localhost:8000/api/v1/strategy/<STRATEGY_ID>/grid
```

---

### 4. AI Content Director (`content-plan`)

#### `POST /api/v1/content-plan/generate`
Fuses the ML strategy output (`strategy_id` or inline `top_windows` / `format_split`) with an optional `brand_brief` to generate and persist `5` to `7` unique 4-part blueprints via Groq LLM (with format fidelity, uniqueness validation, targeted slot repair, and deterministic offline fallback).

**Request Body (`ContentPlanGenerateRequest`):**
- `strategy_id` *(optional UUID)*: Loads persisted 504-slot grid and strategy snapshot from DB if present
- `platform`: `"instagram"` | `"tiktok"`
- `business_niche`, `campaign_goal`, `audience_timezone`
- `top_windows`, `format_split`, `feature_importance_families`, `hook_rules`
- `brand_brief` *(optional, max `1500` chars)*: Strategic note, offer, or brand positioning
- `language`: `"en"` | `"ar"` (default `"en"`)
- `num_posts`: integer `5..7` (default `6`)

```bash
curl -X POST http://localhost:8000/api/v1/content-plan/generate \
  -H "Content-Type: application/json" \
  -d '{
    "strategy_id": "<STRATEGY_ID>",
    "platform": "instagram",
    "business_niche": "ecommerce",
    "campaign_goal": "engagement_saves",
    "audience_timezone": "Africa/Cairo",
    "brand_brief": "New minimalist skincare store launching our first summer hydration kit.",
    "language": "en",
    "num_posts": 6
  }'
```

**Response Summary (`200 OK`):** Returns `plan_id`, `strategy_id`, `generation_source` (`"groq"` or `"fallback"`), `llm_model`, and `posts[]` where each post includes `id`, `platform`, `format`, `day_of_week`, `day_name`, `time_slot`, `scheduled_at`, `objective`, `hook_3s`, `visual_body`, `cta`, `caption`, `hashtags`, `status`, `ml_confidence_score`, and `rationale`.

#### `GET /api/v1/content-plan/latest`
Returns the latest persisted `ContentPlanResponse` (or `null` if no plans exist yet).

```bash
curl http://localhost:8000/api/v1/content-plan/latest
```

#### `PATCH /api/v1/content-plan/posts/{post_id}`
Applies partial inline edits to any post field (`platform`: `"instagram" | "tiktok" | "both"`, `format`, `day_of_week`, `time_slot` in `HH:MM`, `objective`, `hook_3s`, `visual_body`, `cta`, `caption`, `hashtags` automatically `#`-normalized, or `status`: `"draft" | "edited" | "approved" | "scheduled" | "published_queued"`).

```bash
curl -X PATCH http://localhost:8000/api/v1/content-plan/posts/<POST_ID> \
  -H "Content-Type: application/json" \
  -d '{
    "platform": "both",
    "status": "approved",
    "time_slot": "20:00",
    "hashtags": ["skincare", "summerglow"]
  }'
```

#### `POST /api/v1/content-plan/posts/{post_id}/regenerate`
Regenerates a single post via Groq LLM using optional user `instruction` and `language` while passing sibling hooks to avoid duplication and preserving all other posts in the plan.

```bash
curl -X POST http://localhost:8000/api/v1/content-plan/posts/<POST_ID>/regenerate \
  -H "Content-Type: application/json" \
  -d '{
    "instruction": "Make the 3-second hook punchier and focus on dry skin in humid weather.",
    "language": "en"
  }'
```

---

### 5. Interactive Content Calendar & Automation Queue

#### `POST /api/v1/calendar/schedule`
Commits approved or explicitly listed posts (`post_ids`), or all posts when `approve_all: true`, into the Content Calendar with `queue_status` (`"scheduled"` or `"published_queued"`).

```bash
curl -X POST http://localhost:8000/api/v1/calendar/schedule \
  -H "Content-Type: application/json" \
  -d '{
    "plan_id": "<PLAN_ID>",
    "approve_all": true,
    "queue_status": "scheduled"
  }'
```

#### `GET /api/v1/calendar/posts`
Lists all scheduled/queued calendar posts, optionally filtered by `?plan_id=<PLAN_ID>`.

```bash
curl "http://localhost:8000/api/v1/calendar/posts"
```

#### `GET /api/v1/automation/queue`
Exports the structured multi-platform publishing queue (`schema_version: "2.0-publishing-queue"`). Posts marked `platform: "both"` expand cleanly into separate `instagram` and `tiktok` queue jobs with `cross_posted: true`.

```bash
curl "http://localhost:8000/api/v1/automation/queue"
```

---

### 6. Headless Enterprise Endpoints (Blueprint, Scheduler & Closed-Loop Feedback)

These endpoints remain 100% active and tested for automated integrations and Phase 4 residual learning:

- **`POST /api/v1/blueprint/generate` & `GET /api/v1/blueprint/{blueprint_id}`:** Generates a single-slot blueprint enforced by `numeric_guard` (rejects ungrounded numbers) and `StrategyPredictor.rescore()`.
- **`POST /api/v1/scheduler/plan`, `GET /api/v1/scheduler/{schedule_id}`, `GET /api/v1/scheduler/{schedule_id}/export.ics`:** Allocates publishing slots across a calendar horizon with min-gap constraints, format rotation, and RFC-5545 `.ics` export.
- **`POST /api/v1/feedback/log-actuals` & `GET /api/v1/feedback/strategy/{strategy_id}/residuals`:** Requires an `Idempotency-Key` header; logs real post performance (`likes`, `comments`, `shares`, `saves`, `reach`, `maturity_hours`) and persists normalized prediction residuals plus `within_p10_p90` interval checks.
