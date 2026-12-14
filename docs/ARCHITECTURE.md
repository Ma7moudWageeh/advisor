# System Architecture & Technical Design (`docs/ARCHITECTURE.md`)

AdVisor is a full-stack AI social media strategy and content planning platform engineered around a strict separation between **deterministic machine learning optimization** and **generative creative direction**.

---

## 1. End-to-End Architecture

```mermaid
flowchart LR
    subgraph Client["React 18 + Vite + Tailwind Frontend (EN / AR RTL)"]
        S1["Step 1: Best Times<br/>(StrategyPage + 7x24 Heatmap)"]
        S2["Step 2: Content Ideas<br/>(ContentStudio + Brief + Inline Edit)"]
        S3["Step 3: Calendar<br/>(ContentCalendar + Multi-Platform Queue)"]
        S1 --> S2 --> S3
    end

    subgraph API["FastAPI REST API (/api/v1)"]
        R1["/strategy/* & /health & /model-info"]
        R2["/content-plan/* & /llm/status"]
        R3["/calendar/* & /automation/queue"]
        R4["Headless APIs: /blueprint, /scheduler, /feedback"]
    end

    subgraph ML["Deterministic ML Engine (ml_engine/)"]
        LGBM["3 Independent LightGBM Ensembles<br/>(K=10 Bags + P10/P90 Quantiles)"]
        GRID["504-Slot Grid Search +<br/>Constrained Format Mix + TreeSHAP"]
        LGBM --> GRID
    end

    subgraph LLM["AI Content Director (backend/app/services/)"]
        CD["ContentDirectorService<br/>(ML + Strategic Brief Fusion)"]
        VAL["Format Fidelity, Uniqueness &<br/>Targeted Repair Validator"]
        GROQ["OpenAICompatibleLLMClient<br/>(Groq API / Offline 7-Angle Fallback)"]
        CD --> GROQ --> VAL
    end

    subgraph DB["SQLAlchemy Persistence (SQLite / PostgreSQL)"]
        T1["strategies · predictions (504 grid)<br/>strategy_payloads"]
        T2["content_plans · scheduled_posts"]
        T3["blueprints · schedules · schedule_slots<br/>actuals · residuals"]
    end

    S1 <--> R1
    S2 <--> R2
    S3 <--> R3
    R1 --> ML
    R1 <--> T1
    R2 --> CD
    R2 <--> T2
    R3 <--> T2
    R4 <--> T3
    CD -. reads persisted 504 grid .-> T1
```

---

## 2. Core Architectural Separation of Concerns (Principle P1)

AdVisor enforces **"Code Calculates, AI Explains & Structures"**:

### 2.1 Deterministic ML Engine (`ml_engine/`)
- Loads versioned model artifacts once at FastAPI startup via `StrategyPredictor.get_bundle()` (`backend/app/main.py` lifespan handler).
- Given `(platform, business_niche, campaign_goal, follower_count, audience_timezone)`:
  - Evaluates all **504 candidate slots** (`7 days × 24 hours × 3 formats`) using the objective-specific LightGBM ensemble (`S_reach`, `S_save`, or `S_loyalty`).
  - Ranks peak windows with `confidence_score`, $[P_{10}, P_{90}]$ intervals, and `% lift vs. grid mean`.
  - Computes the constrained **format mix** (`reel` / `carousel` / `static` summing to `1.00`, each $\ge 0.10$).
  - Computes **TreeSHAP** normalized feature-family importances (`timing`, `format`, `hook`, `hashtags`, `niche`) and CI-gated hook rules.
- Persists both the strategy metadata and the entire **504-row prediction grid** to SQLite/PostgreSQL (**Principle P6**) for closed-loop residual tracking.

### 2.2 AI Content Director (`backend/app/services/content_director_service.py` & `llm_client.py`)
- **Python owns the schedule & quotas:** Deterministically selects 5–7 weekly posting slots from the persisted 504-grid (enforcing day/hour diversity) and allocates exact format counts via Hamilton's largest-remainder method.
- **Groq LLM (`OpenAICompatibleLLMClient`) owns the creative direction:** Fuses the deterministic ML slots, format quotas, hook rules, and the user's optional `brand_brief` (strategic note) into a cohesive weekly content arc of 4-part blueprints (`objective`, `hook_3s`, `visual_body`, `cta`, plus `caption` and `hashtags`) in English or Arabic.
- **Post-Generation Quality Gates & Targeted Repair:**
  1. **Exact Slot Count & 1:1 Mapping:** Maps returned items to `slot_index` without duplicating any post across two slots.
  2. **Strict Format Fidelity:** Rejects Carousel slide markers (`Slide 1` / `شريحة 1`) inside `static` or `reel` posts and rejects video timestamps inside `static` or `carousel` posts.
  3. **Brief Non-Echoing:** Detects and rejects verbatim copy-paste of long `brand_brief` text into `hook_3s` (`>= 0.72` token overlap).
  4. **Cross-Post Uniqueness:** Computes combined `SequenceMatcher` + token Jaccard similarity across all accepted posts (`hook_sim >= 0.60` or `body_sim >= 0.78` triggers rejection).
  5. **Targeted Repair Call:** Issues a focused repair prompt regenerating *only* defective slots while passing already-accepted hooks as a `DO_NOT_REPEAT` list.
  6. **Graceful Offline Fallback:** When `LLM_ENABLED=false` or the upstream gateway fails, falls back cleanly to a 7-angle deterministic bilingual template bank (`WEEKLY_ARC_ROLES_EN` / `WEEKLY_ARC_ROLES_AR`).
- **Headless Blueprint Guard (`backend/app/services/llm/validators.py`):** For the `/api/v1/blueprint/generate` endpoint, `numeric_guard` strictly rejects any LLM-hallucinated statistics not grounded in the input payload.

---

## 3. Database Schema Overview (`backend/app/db/models.py`)

Managed via SQLAlchemy 2.0 ORM (`SQLite` by default for local development via `DATABASE_URL="sqlite:///./advisor.db"`, PostgreSQL-ready without schema changes):

| Table | Model Class | Purpose |
|:---|:---|:---|
| `strategies` | `Strategy` | Core strategy request inputs, active `model_version`, `feature_schema_hash`, and creation timestamp (`strategy_id` UUID PK). |
| `predictions` | `Prediction` | Full 504-candidate LightGBM grid per strategy (`day_of_week`, `hour_local`, `format`, `predicted_score`, `score_p10`, `score_p90`, `confidence_score`, `rank`). |
| `strategy_payloads` | `StrategyPayload` | Serialized JSON blobs for `format_split`, `family_importance`, `hook_rules`, and `provenance`. |
| `content_plans` | `ContentPlan` | Weekly AI Content Director plans linked to `strategy_id`, storing `language`, `brand_brief`, `generation_source` (`groq` / `fallback`), `llm_model`, and `strategy_snapshot_json`. |
| `scheduled_posts` | `ScheduledPost` | Individual editable 4-part blueprint posts (`platform`: `instagram \| tiktok \| both`, `format`, `day_of_week`, `time_slot`, `scheduled_at`, `objective`, `hook_3s`, `visual_body`, `cta`, `caption`, `hashtags`, `status`, `ml_confidence_score`, `rationale`). |
| `blueprints` | `Blueprint` | Headless single-slot blueprint records with `numeric_guard` validation telemetry. |
| `schedules` & `schedule_slots` | `Schedule`, `ScheduleSlot` | Headless deterministic calendar plans supporting RFC-5545 `.ics` export. |
| `actuals` & `residuals` | `Actual`, `Residual` | Closed-loop post-publication outcomes (idempotent via `idempotency_key`) and computed prediction residuals + `within_p10_p90` flags. |

---

## 4. Frontend Consumer UX & Bilingual RTL Design (`frontend/`)

Built with **React 18**, **TypeScript 5.7**, **Vite 6**, and **Tailwind CSS 3.4**, the frontend presents a calm, jargon-free 3-step consumer workflow inside `AppShell.tsx`:

| Step | Tab / View | Primary Component | Capabilities |
|:---:|:---|:---|:---|
| **1** | **Best Times** | `StrategyPage.tsx` | Account setup form (`platform`, `business_niche`, `campaign_goal`, `follower_count`, `audience_timezone`), Top 5 peak windows (`TopWindowsList`), Format Mix donut (`FormatSplitDonut`), interactive 7×24 activity heatmap (`TimingHeatmap`), and driver impact bars (`ImportanceBars`). |
| **2** | **Content Ideas** | `ContentStudio.tsx` | Strategic brief input, EN/AR content language & post-count selector (`5–7` posts), Groq-powered weekly 4-part blueprint generation, inline editing (`PATCH`), single-post AI rewrite with custom feedback (`POST .../regenerate`), copy-to-clipboard, and one-click approval into the Calendar. |
| **3** | **Calendar** | `ContentCalendar.tsx` | Weekly visual grid & list views, platform filter (`All` / `Instagram` / `TikTok`), quick slot rescheduling (day, hour, platform, status), and schedule export (`advisor-weekly-schedule.json` automation queue or copied summary). |

### Bilingual English + Arabic (RTL) Architecture
- Managed by [`frontend/src/i18n/useLocale.tsx`](../frontend/src/i18n/useLocale.tsx) and [`translations.ts`](../frontend/src/i18n/translations.ts).
- Toggling the header language button dynamically updates `document.documentElement.dir` (`"ltr"` ↔ `"rtl"`), `document.documentElement.lang` (`"en"` ↔ `"ar"`), document title (`AdVisor` ↔ `أدفايزر`), and persists choice to `localStorage`.
- Layout uses CSS/Tailwind logical properties (`text-start`, `text-end`, `ms-*`, `me-*`, `ps-*`, `pe-*`), directional icon mirroring (`dir === "rtl" && "rotate-180"`), and dedicated Arabic typography (`Cairo`) alongside English `Plus Jakarta Sans` / `Inter` / `JetBrains Mono`.
- Brand color governance follows the **60-30-10 rule** documented in [`docs/02_brand_guidelines.md`](02_brand_guidelines.md) and verified by automated tests (`npm test`).
