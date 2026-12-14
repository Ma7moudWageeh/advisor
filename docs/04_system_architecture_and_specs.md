# 04_system_architecture_and_specs.md

> **Project:** AdVisor — Smart Social Media Strategy Assistant
> **Document role:** Single source of truth for repository layout, data/execution flow, API contracts, frontend design system, and build order.
> **Depends on:** `advisor_project_proposal.md`, `advisor_brand_guidelines.md`, `03_ml_data_blueprint.md`
> **Spec version:** 1.0 | **Status:** Approved for Phase 0 scaffolding

---

## 0. Governing Principles & Binding Decisions

| # | Principle | Enforcement mechanism |
|---|-----------|-----------------------|
| P1 | **Code calculates, AI explains & structures.** No LLM ever produces a posting time, percentage, score, or format ratio. | LLM receives ML output as read-only JSON; `numeric_guard` validator rejects any LLM-emitted number not present in the payload. |
| P2 | **Real data only.** Synthetic datasets (e.g., the 30k-row Kaggle file) are blocked from training. | `schema_validator` rejects rows lacking a registered `data_source`; CI test greps the manifest for blocked sources. |
| P3 | **Zero leakage.** Predictor matrix X holds pre-publication features only. | `feature_builder.FEATURE_COLUMNS` is a frozen allow-list; unit test asserts no post-publication column can enter X. |
| P4 | **Three independent ensembles**, one per goal (`reach`, `saves`, `loyalty`). | Separate artifacts, separate target encoders, separate hyperparameters. |
| P5 | **Provenance travels with every number.** Observed vs calibrated is never hidden. | `saves_source`, `reach_source`, `sample_weight` columns persist to training; API surfaces `data_provenance`. |
| P6 | **Closed-loop ready from day one.** Every prediction is persisted with a `strategy_id` for later residual learning. | `predictions` table written inside `/strategy/recommend`. |

### 0.1 Resolved interpretations (flagged for your confirmation)

| ID | Item | Decision taken in this spec |
|----|------|------------------------------|
| D1 | Blueprint §4 states "17 features" and §1.2 says `platform` is a model input. | Spec uses **17 pre-publication features + 1 platform indicator (`is_tiktok`) = 18 columns**. Count: niche TE (1) + hour sin/cos (2) + dow sin/cos (2) + `is_weekend` (1) + format one-hot (3) + hook/caption (8) = 17. |
| D2 | Blueprint stores timestamps in UTC. | Raw store is UTC. Model features (`hour`, `day_of_week`) are derived in the **audience timezone** (default `Africa/Cairo`, request-overridable) because posting-hour effects are local-clock effects. |
| D3 | Target normalization "within niche and account size". | Targets are converted to **within-group standardized scores** over `(platform, business_niche, follower_bucket)` before training (see §2, Stage 5). |
| D4 | "Confidence scores" for windows. | `confidence_score` = fraction of K=10 bagged models that place the slot in their top-k, combined with interval width (defined in §2, Stage 8). Not a probability of virality. |
| D5 | Scores are not engagement percentages. | API returns normalized scores and `lift_vs_grid_mean_pct` (computed from the grid). It never claims absolute engagement rates. |

---

## 1. Complete Repository Directory Tree

```text
advisor/
├── README.md                                   # Project overview, quickstart, links to specs 01–04
├── Makefile                                    # make setup | ingest | calibrate | train | serve | test | lint
├── pyproject.toml                              # Python 3.11+ deps, ruff/mypy/pytest config
├── .env.example                                # LLM_API_KEY, DATABASE_URL, ARTIFACT_DIR, DEFAULT_TZ, etc.
├── .gitignore                                  # Ignores data/raw/**, data/processed/**, ml_engine/artifacts/**
├── docker-compose.yml                          # api + db + frontend dev stack
│
├── docs/
│   ├── 01_project_proposal.md                  # Copy of proposal (context)
│   ├── 02_brand_guidelines.md                  # Copy of brand spec
│   ├── 03_ml_data_blueprint.md                 # Copy of ML/data blueprint
│   ├── 04_system_architecture_and_specs.md     # THIS FILE
│   └── decisions/ADR-000X-*.md                 # Architecture decision records (one per later change)
│
├── data/
│   ├── README.md                               # Source licenses, citation, download instructions per tier
│   ├── raw/                                    # Immutable originals (gitignored)
│   │   ├── tier_a_instagram_insights/          # Real Insights export (119-post anchor dataset)
│   │   ├── tier_b_tiktok/                      # Open TikTok corpus (Shofo / TikTok-200K / 10M subset)
│   │   └── tier_c_instagram_public/            # Spanish influencers, Apify archive, live-pull JSONL
│   ├── processed/                              # Pipeline outputs (gitignored, versioned by hash)
│   │   ├── unified_posts.parquet               # Unified schema, all tiers, pre-calibration
│   │   ├── calibrated_posts.parquet            # Tier C saves/reach imputed; saves_source flagged
│   │   ├── features_{reach,saves,loyalty}.parquet  # X matrices + y + sample_weight per objective
│   │   └── manifest.json                       # Row counts, source hashes, schema version, build timestamp
│   ├── schemas/
│   │   └── unified_schema.yaml                 # Machine-readable Unified Data Schema (columns, dtypes, enums, nullability)
│   └── seeds/
│       ├── niche_keywords.yaml                 # Keyword/hashtag lexicon per niche (E-Commerce, B2B SaaS, Fitness, Creators) for TikTok niche assignment
│       ├── demo_requests.json                  # Canned API requests for demos and smoke tests
│       ├── golden_expected.json                # Frozen expected outputs for regression tests on a fixed model artifact
│       └── cold_start_defaults.yaml            # follower_count=10000 default, tz default, baseline format priors
│
├── ml_engine/
│   ├── __init__.py
│   ├── config.py                               # Typed settings: paths, seeds, K bagging, m smoothing, weights, floors
│   ├── constants.py                            # FEATURE_COLUMNS allow-list, NICHES, FORMATS, GOALS, WEIGHTS (observed=1.0, calibrated=0.5)
│   │
│   ├── ingestion/
│   │   ├── tier_a_loader.py                    # Reads Insights anchor; maps columns to unified schema; sets *_source=observed
│   │   ├── tier_b_loader.py                    # Reads TikTok corpus; collect_count->saves, play_count->reach proxy; sets observed
│   │   ├── tier_c_loader.py                    # Reads public IG metadata; saves/reach left null pending calibration
│   │   ├── niche_assigner.py                   # Assigns business_niche to unlabeled rows via niche_keywords.yaml (rules first, confidence flag)
│   │   └── schema_validator.py                 # Enforces unified_schema.yaml; blocks synthetic/unknown sources; dedupes post_id
│   │
│   ├── preprocessing/
│   │   ├── timezone_utils.py                   # UTC -> audience-timezone conversion; hour/dow derivation; DST-safe
│   │   ├── hook_extractor.py                   # First line / first sentence, max 125 chars; Arabic-aware (،؟ and RTL); hashtag parsing
│   │   ├── feature_builder.py                  # Builds the 18 predictor columns; owns the leakage allow-list
│   │   ├── group_normalizer.py                 # Within (platform, niche, follower_bucket) standardization of targets
│   │   └── target_builder.py                   # Computes S_reach, S_save, S_loyalty from raw columns with documented epsilons
│   │
│   ├── calibration/
│   │   ├── common_features.py                  # Feature set shared by Tier A and Tier C (likes, comments, followers, hashtags, caption len)
│   │   ├── hurdle_saves.py                     # Two-part saves model: P(saves>0) logistic + log1p(saves|>0) OLS; Duan smearing; OLS-only fallback if zero-rate <2%
│   │   ├── ols_reach.py                        # Ridge-regularized OLS on log reach/impressions (reach_proxy flag if only Impressions exists)
│   │   ├── calibration_eval.py                 # Nested grouped CV on Tier A; bootstrap CIs; must beat naive baselines
│   │   └── apply_calibration.py                # Imputes Tier C saves/reach; writes saves_source=calibrated, w=0.5, adds calibration_sigma
│   │
│   ├── encoding/
│   │   └── target_encoder.py                   # Smoothed Out-of-Fold TE: (n_c*mean_c + m*global)/(n_c+m), m in [10,20]; fit per objective; persisted for inference
│   │
│   ├── training/
│   │   ├── cv_splits.py                        # GroupKFold by account_id (never split an account across folds); optional time-forward split
│   │   ├── sample_weights.py                   # observed=1.0 / calibrated=0.5; optional platform rebalancing
│   │   ├── train_objective.py                  # Trains one objective: K=10 bagged LightGBM mean models + P10/P90 quantile heads
│   │   ├── train_all.py                        # Orchestrates reach, saves, loyalty; writes artifacts + model_card.json
│   │   ├── tuning.py                           # Optuna search over grouped CV; budgeted per objective
│   │   └── evaluate.py                         # Grouped-CV metrics, baselines, observed-only holdout report, slot-ranking stability
│   │
│   ├── inference/
│   │   ├── artifact_loader.py                  # Loads models, encoders, normalizer stats; validates feature_schema_version hash
│   │   ├── candidate_grid.py                   # Builds 24x7x3 = 504 candidates; scores each with all K bagged models
│   │   ├── window_ranker.py                    # Top-k windows, per-slot P10/P90, confidence_score, lift_vs_grid_mean_pct
│   │   ├── format_mix.py                       # Constrained split: p_f = floor + (1-3*floor)*softmax(score_f/T); floor>=0.10
│   │   ├── hook_rules.py                       # Derives data-backed hook rules from SHAP stats with bootstrap CI gating
│   │   └── predictor.py                        # Facade: recommend(request) -> deterministic StrategyResult; rescore(draft) for blueprint check
│   │
│   ├── explain/
│   │   ├── shap_attribution.py                 # TreeSHAP over candidate grid + draft; mean |SHAP| aggregation
│   │   └── family_mapping.py                   # Maps features -> families: timing, format, hook, hashtags, niche; normalizes to sum 1
│   │
│   ├── artifacts/                              # Gitignored model registry
│   │   └── v{YYYYMMDD}_{hash}/                 # {reach,saves,loyalty}_models.joblib, encoders.joblib, normalizer.json, model_card.json, schema_hash.txt
│   │
│   └── tests/
│       ├── test_feature_leakage.py             # X columns == allow-list; fails on any post-pub field
│       ├── test_targets.py                     # Formula correctness on hand-computed rows
│       ├── test_target_encoder.py              # OOF property: no row sees its own label
│       ├── test_cyclical_features.py           # hour 23 and 0 are adjacent in sin/cos space
│       ├── test_calibration.py                 # Hurdle/OLS shape, flags, weights
│       ├── test_format_mix.py                  # Sum=1, every p_f >= 0.10 for all inputs
│       ├── test_grid.py                        # Exactly 504 candidates; deterministic under fixed seed
│       └── test_golden.py                      # Output matches data/seeds/golden_expected.json
│
├── backend/
│   ├── app/
│   │   ├── main.py                             # FastAPI factory, CORS, router mounting, lifespan (loads ML artifacts once)
│   │   ├── core/
│   │   │   ├── config.py                       # Env-driven settings (pydantic-settings)
│   │   │   ├── errors.py                       # Typed exceptions -> uniform error envelope
│   │   │   ├── logging.py                      # Structured JSON logs with request_id
│   │   │   └── security.py                     # API key / rate limiting hooks (MVP: simple key)
│   │   ├── api/v1/
│   │   │   ├── health.py                       # GET /health, GET /model-info (versions, provenance summary)
│   │   │   ├── strategy.py                     # POST /strategy/recommend
│   │   │   ├── blueprint.py                    # POST /blueprint/generate
│   │   │   ├── scheduler.py                    # POST /scheduler/plan
│   │   │   └── feedback.py                     # POST /feedback/log-actuals
│   │   ├── schemas/
│   │   │   ├── common.py                       # Enums (Platform, Niche, Goal, Format), Meta, ErrorEnvelope
│   │   │   ├── strategy.py                     # Request/response models for recommend
│   │   │   ├── blueprint.py                    # Request/response models for blueprint
│   │   │   ├── scheduler.py                    # Request/response models for plan
│   │   │   └── feedback.py                     # Request/response models for log-actuals
│   │   ├── services/
│   │   │   ├── strategy_service.py             # Calls ml_engine.predictor; persists strategy + prediction rows
│   │   │   ├── blueprint_service.py            # Builds LLM payload from strategy; calls LLM; validates; retries; fallback
│   │   │   ├── llm/
│   │   │   │   ├── client.py                   # Provider-agnostic LLMClient interface + default implementation
│   │   │   │   ├── prompts/                    # Versioned prompt templates (en/ar), JSON-schema-constrained output
│   │   │   │   ├── validators.py               # numeric_guard, hook length, hook-rule conformance, CTA-type check
│   │   │   │   └── fallback_templates.py       # Deterministic template blueprints when LLM fails validation
│   │   │   ├── scheduler_service.py            # Deterministic slot allocation (largest-remainder, min-gap, rotation)
│   │   │   └── feedback_service.py             # Validates actuals, recomputes scores, writes residuals
│   │   ├── db/
│   │   │   ├── models.py                       # SQLAlchemy tables (see §3.5)
│   │   │   ├── session.py                      # Engine/session factory (SQLite dev, Postgres prod)
│   │   │   └── migrations/                     # Alembic versions
│   │   └── repositories/
│   │       ├── strategy_repo.py                # CRUD for strategies/predictions
│   │       ├── blueprint_repo.py               # CRUD for blueprints
│   │       ├── schedule_repo.py                # CRUD for schedules/slots
│   │       └── feedback_repo.py                # CRUD for actuals/residuals
│   └── tests/
│       ├── test_strategy_api.py                # Contract tests incl. 10% floor, sum=1, 504-grid provenance
│       ├── test_blueprint_api.py               # LLM mocked; numeric_guard and fallback paths
│       ├── test_scheduler_api.py               # Split adherence, min-gap, DST, month rollover
│       └── test_feedback_api.py                # Idempotency, residual math, validation errors
│
└── frontend/
    ├── package.json                            # React 18, TypeScript, Vite, Tailwind, TanStack Query, Recharts, i18next
    ├── tailwind.config.ts                      # Consumes theme/tailwind.preset.ts
    ├── postcss.config.js
    ├── index.html                              # Font preloads (Plus Jakarta Sans, Inter, Cairo, JetBrains Mono)
    └── src/
        ├── main.tsx                            # App bootstrap, providers
        ├── App.tsx                             # Router, layout shell, theme + direction provider
        ├── theme/
        │   ├── tokens.ts                       # Brand color/spacing/radius tokens (single source of truth)
        │   ├── tailwind.preset.ts              # Maps tokens to Tailwind theme
        │   ├── fonts.css                       # @font-face / font-family stacks incl. Arabic
        │   └── ThemeProvider.tsx               # Dark default, light for print/docs; sets dir=rtl for Arabic
        ├── api/
        │   ├── client.ts                       # Typed fetch wrapper, error envelope handling
        │   ├── types.ts                        # Types generated from backend OpenAPI
        │   └── hooks.ts                        # useRecommend, useBlueprint, useSchedulePlan, useLogActuals
        ├── components/
        │   ├── ui/                             # Button (variants: primary=coral, brand, ghost), Card, Badge, Tabs, Select, Slider, Skeleton, Toast
        │   ├── brand/                          # LogoMark (AV wave + coral chevron SVG), GradientBar, HookBadge
        │   ├── layout/                         # AppShell, SideNav, TopBar, StepProgress (3-step workflow)
        │   ├── strategy/
        │   │   ├── StrategyForm.tsx            # Platform, niche, goal, followers, timezone; "Generate Strategy" coral CTA
        │   │   ├── TimingHeatmap.tsx           # 7x24 grid, blue->violet scale, single coral peak cell
        │   │   ├── TopWindowsList.tsx          # Ranked windows with confidence meter and interval
        │   │   ├── FormatSplitDonut.tsx        # 3-segment split with 10% floor marker
        │   │   ├── ImportanceBars.tsx          # SHAP family importances (gradient bars)
        │   │   ├── HookRulesPanel.tsx          # Data-backed rules with CI and support n
        │   │   └── ProvenanceNotice.tsx        # Observed vs calibrated share, warnings
        │   ├── blueprint/
        │   │   ├── BlueprintStudio.tsx         # Topic input, language toggle, generate action
        │   │   ├── BlueprintCard.tsx           # 4-part card: Objective, Hook, Pacing, CTA
        │   │   ├── PacingTimeline.tsx          # Scene/slide timeline with durations
        │   │   └── ValidationStatus.tsx        # Guard results (hook rules passed, numeric guard)
        │   ├── scheduler/
        │   │   ├── PlanControls.tsx            # Horizon, posts/week, min gap, blackout dates; "Auto-Schedule" coral CTA
        │   │   ├── WeekCalendar.tsx            # Weekly grid with slot chips
        │   │   ├── MonthCalendar.tsx           # Monthly view with format coloring
        │   │   └── SlotDrawer.tsx              # Slot detail, linked blueprint, export
        │   └── feedback/
        │       ├── ActualsForm.tsx             # Enter or import actual reach/saves/shares/etc.
        │       └── ResidualChart.tsx           # Predicted vs actual, residual trend (Phase 4 surface)
        ├── pages/
        │   ├── StrategyPage.tsx                # Step 1
        │   ├── BlueprintPage.tsx               # Step 2
        │   ├── SchedulerPage.tsx               # Step 3
        │   └── FeedbackPage.tsx                # Phase 4 stub in MVP
        ├── i18n/
        │   ├── en.json
        │   └── ar.json                         # Arabic strings; RTL-aware
        └── lib/
            ├── format.ts                       # Number, date, timezone formatters
            └── a11y.ts                         # Contrast helpers, focus management
```

---

## 2. End-to-End Data & Execution Flow

### 2.1 Pipeline Diagram

```text
 OFFLINE (build time)
 ═══════════════════════════════════════════════════════════════════════════════════
 TIER A  Instagram Insights Anchor ──┐ (observed saves/impressions; calibration only)
 TIER B  TikTok Open Corpus ─────────┼─► ingestion/* ─► schema_validator ─► unified_posts.parquet
 TIER C  Public Instagram Metadata ──┘        (UTC timestamps, niche assignment, source flags)
                                                          │
                          ┌───────────────────────────────┴───────────────┐
                          ▼                                                │
              calibration/ (fit on Tier A only)                            │
              • hurdle_saves (logit + OLS)                                 │
              • ols_reach (ridge OLS)                                      │
              apply to Tier C ─► saves_source=calibrated, w=0.5            │
                          │                                                │
                          ▼                                                ▼
                 calibrated_posts.parquet ◄────────── Tier A/B stay observed, w=1.0
                          │
                          ▼
        preprocessing/: local-tz hour/dow ─► sin/cos ─► hook extraction ─► 18 features
                        targets S_reach / S_save / S_loyalty ─► group normalization
                          │
                          ▼
        encoding/: nested OOF target encoding of niche (per objective)
                          │
                          ▼
        training/: 3 separate ensembles (GroupKFold by account_id, sample weights)
          ┌───────────────┬────────────────┬──────────────────┐
          ▼               ▼                ▼
      S_reach model   S_save model    S_loyalty model        (each = 10 bagged mean models + P10/P90 heads)
          └───────────────┴────────────────┴──────────────────┘
                          ▼
                 artifacts/v{date}_{hash}/  (+ model_card.json, schema_hash)

 ONLINE (request time)
 ═══════════════════════════════════════════════════════════════════════════════════
 POST /strategy/recommend ─► select model by campaign_goal
        ─► build 504 candidates (24h × 7d × 3 formats; niche, platform, followers fixed)
        ─► score all candidates with K bagged models ─► per-slot mean, P10, P90, top-k frequency
        ─► rank windows + confidence_score + lift_vs_grid_mean_pct
        ─► format_mix (floor 0.10) from per-format mean predicted score
        ─► TreeSHAP over grid ─► family importances (sum=1) ─► hook rules (CI-gated)
        ─► persist strategy + predictions (strategy_id) ─► respond
                          │ (deterministic payload only)
                          ▼
 POST /blueprint/generate ─► LLM receives {goal, slot, format, hook_rules, topic, language}
        ─► structured JSON (objective, hook, pacing, CTA)
        ─► validators: numeric_guard, hook-rule conformance (re-extract features), CTA type
        ─► ML re-score of the hook draft (deterministic) ─► retry ≤2 ─► fallback template
                          │
                          ▼
 POST /scheduler/plan ─► allocate posts per format (largest remainder on split)
        ─► assign to ranked windows with min-gap + rotation ─► weekly / monthly calendar
        ─► link blueprints ─► persist schedule (publisher adapter is an interface stub in MVP)
                          │
                          ▼
 POST /feedback/log-actuals ─► recompute actual scores with identical formulas
        ─► residual = actual − predicted (per objective) ─► persist (Phase 4 training input)
```

### 2.2 Stage-by-Stage Contract

| Stage | Module | Input | Output | Key rules |
|-------|--------|-------|--------|-----------|
| 1. Ingest | `ml_engine/ingestion/*` | Raw files | Unified rows | UTC timestamps; `data_source` mandatory; Tier A/B `saves_source=observed`. |
| 2. Niche assignment | `niche_assigner.py` | Unlabeled TikTok rows | `business_niche` + `niche_confidence` | Rule-based on `niche_keywords.yaml`; rows below confidence threshold are dropped from training, not guessed. |
| 3. Calibration | `calibration/*` | Tier A fit set, Tier C rows | Imputed saves/reach | Fit on Tier A only. Calibration may use likes/comments (post-publication) because it imputes **targets**, never X. |
| 4. Features | `feature_builder.py` | Calibrated rows | 18-column X | Allow-list enforced. Cold-start follower default 10,000. |
| 5. Targets & normalization | `target_builder.py`, `group_normalizer.py` | Raw counts | Standardized `y` | Raw formulas per blueprint §5; then z-score within `(platform, niche, follower_bucket)`; follower buckets: `<10k`, `10k–100k`, `100k–1M`, `>1M`. |
| 6. Encoding | `target_encoder.py` | `business_niche`, `y` | `niche_te` | Nested OOF, smoothing m=10–20, fit per objective. |
| 7. Training | `training/*` | X, y, weights | 3 artifacts | GroupKFold by `account_id`; `sample_weight` from source flag. |
| 8. Inference grid | `inference/*` | Request | Ranked windows | 504 candidates; `confidence_score = 0.6 × top-k frequency across K bags + 0.4 × (1 − normalized P10–P90 width)`, clipped to [0,1]. Capped at 0.5 when the slot's format has insufficient training support for that platform. |
| 9. Format mix | `format_mix.py` | Per-format mean scores | `p_reel, p_carousel, p_static` | `p_f = 0.10 + 0.70 × softmax(z_f / T)`; guarantees sum=1 and every `p_f ≥ 0.10`; `T` fixed in config. |
| 10. Explain | `explain/*` | Models + grid | Family importances | Mean `|SHAP|` per feature, grouped into 5 families, normalized to sum 1. |
| 11. Hook rules | `hook_rules.py` | SHAP values per hook feature | Rule list | A rule is emitted only if the bootstrap 95% CI of its SHAP effect excludes zero and `n_support ≥ threshold`. |

### 2.3 Training Targets (verbatim from blueprint)

```text
S_reach   = ln(1 + Reach / (Followers + 1.0))
S_save    = Saves / (Likes + Saves + 10.0)
S_loyalty = (3.0 * Shares + 2.0 * Comments) / (Likes + 10.0)
```

### 2.4 Hook Features (8) and Full Feature Allow-List (18)

```text
niche_te
sin_hour, cos_hour, sin_dow, cos_dow, is_weekend
is_reel, is_carousel, is_static_image
hook_length_chars, hook_word_count, hook_has_number, hook_has_question,
hook_has_exclamation, total_caption_words, hashtag_count, hashtag_density
is_tiktok                         # platform indicator (decision D1)
```

During the 504-slot grid, hook/caption features are held at **niche-platform medians** (or the user's draft if supplied), so the ranking isolates timing and format. Hook rules come from SHAP on the hook family, not from the grid.

---

## 3. API Contracts & Data Schemas

**Conventions (all endpoints):**
- Base path `/api/v1`, JSON, UTF-8. Timestamps are ISO-8601 with offset. Enums are lowercase snake_case.
- Every response includes `meta`: `{ "request_id": "uuid", "model_version": "v20261101_ab12cd", "feature_schema_hash": "…", "generated_at": "ISO-8601" }`.
- Error envelope for 4xx/5xx: `{ "error": { "code": "string", "message": "string", "details": [ { "field": "string", "issue": "string" } ] }, "meta": { … } }`.
- Pydantic v2 models with `extra="forbid"`; unknown fields return `422`.

**Shared enums**

| Enum | Values |
|------|--------|
| `Platform` | `instagram`, `tiktok` |
| `BusinessNiche` | `ecommerce`, `b2b_saas`, `fitness`, `creators` |
| `CampaignGoal` | `reach_discovery`, `engagement_saves`, `audience_loyalty` |
| `FormatType` | `reel`, `carousel`, `static` |
| `DayOfWeek` | integer 0=Monday … 6=Sunday (matches blueprint) |

**Goal → model mapping:** `reach_discovery → S_reach`, `engagement_saves → S_save`, `audience_loyalty → S_loyalty`.

---

### 3.1 `POST /api/v1/strategy/recommend` — Deterministic ML output (no LLM)

**Request**

```json
{
  "platform": "instagram",
  "business_niche": "fitness",
  "campaign_goal": "engagement_saves",
  "follower_count": 12500,
  "audience_timezone": "Africa/Cairo",
  "top_k_windows": 5,
  "min_format_share": 0.10,
  "draft_caption": null
}
```

| Field | Type | Constraints |
|-------|------|-------------|
| `platform` | `Platform` | required |
| `business_niche` | `BusinessNiche` | required |
| `campaign_goal` | `CampaignGoal` | required |
| `follower_count` | int \| null | `≥ 0`; null → cold-start default 10,000 and a warning is returned |
| `audience_timezone` | string | valid IANA zone; default `Africa/Cairo` |
| `top_k_windows` | int | 1–10, default 5 |
| `min_format_share` | float | `0.10 ≤ x ≤ 0.30`; values below 0.10 are rejected with `422` (diversity floor is a product rule) |
| `draft_caption` | string \| null | optional; if provided, hook features are taken from it instead of niche medians |

**Response `200`**

```json
{
  "strategy_id": "7b1c6a0e-3f42-4c8e-9d52-1a5f0b9e2c11",
  "inputs_echo": {
    "platform": "instagram",
    "business_niche": "fitness",
    "campaign_goal": "engagement_saves",
    "follower_count_used": 12500,
    "follower_bucket": "10k-100k",
    "audience_timezone": "Africa/Cairo"
  },
  "objective": {
    "target_name": "S_save",
    "formula": "Saves / (Likes + Saves + 10)",
    "score_unit": "within-group standardized score"
  },
  "optimal_windows": [
    {
      "rank": 1,
      "day_of_week": 3,
      "day_name": "Thursday",
      "hour_local": 20,
      "hour_utc": 17,
      "recommended_format": "carousel",
      "predicted_score": 0.84,
      "score_p10": 0.51,
      "score_p90": 1.12,
      "confidence_score": 0.78,
      "lift_vs_grid_mean_pct": 23.4
    }
  ],
  "format_split": {
    "reel": 0.22,
    "carousel": 0.61,
    "static": 0.17,
    "floor_applied": 0.10,
    "sums_to_one": true,
    "per_format_mean_score": { "reel": 0.12, "carousel": 0.55, "static": 0.21 }
  },
  "feature_family_importance": {
    "method": "TreeSHAP mean |value|, normalized",
    "timing": 0.31,
    "format": 0.27,
    "hook": 0.22,
    "hashtags": 0.09,
    "niche": 0.11
  },
  "hook_rules": [
    {
      "rule_id": "hook_has_number_positive",
      "feature": "hook_has_number",
      "condition": "hook_has_number == 1",
      "direction": "increase",
      "mean_shap_effect": 0.06,
      "ci95": [0.03, 0.09],
      "n_support": 1840,
      "text": "Hooks that contain a number are associated with higher predicted score."
    },
    {
      "rule_id": "hook_length_band",
      "feature": "hook_length_chars",
      "condition": "35 <= hook_length_chars <= 70",
      "direction": "increase",
      "mean_shap_effect": 0.04,
      "ci95": [0.01, 0.07],
      "n_support": 2210,
      "text": "Hooks of 35–70 characters score best in this niche."
    }
  ],
  "data_provenance": {
    "training_rows_total": 0,
    "observed_share": 0.0,
    "calibrated_share": 0.0,
    "tiers_used": ["A", "B", "C"],
    "saves_source_for_this_request": "mixed"
  },
  "warnings": [
    {
      "code": "CALIBRATED_SAVES_FORMAT_EXTRAPOLATION",
      "message": "Instagram saves for Reel/Carousel formats are partly calibrated estimates; treat format comparison as indicative."
    }
  ],
  "meta": { "request_id": "…", "model_version": "…", "feature_schema_hash": "…", "generated_at": "…" }
}
```

*(All numeric values above are illustrative placeholders; real values are computed by `ml_engine.inference.predictor`.)*

**Response invariants (enforced by Pydantic validators and tests):**
1. `optimal_windows` length equals `top_k_windows`, sorted by `rank` ascending, ranks contiguous from 1.
2. `0 ≤ confidence_score ≤ 1`; `score_p10 ≤ predicted_score ≤ score_p90`.
3. `format_split.reel + carousel + static == 1.0` (tolerance 1e-9) and each `≥ min_format_share`.
4. `feature_family_importance` family values sum to 1.0 (tolerance 1e-6).
5. `hook_rules` contains only rules whose `ci95` excludes 0 and `n_support ≥ configured threshold`.
6. `hour_local ∈ [0,23]`, `day_of_week ∈ [0,6]`; `hour_utc` derived from `audience_timezone` for the next occurrence.
7. Candidate pool evaluated is exactly 504; the count is exposed in `model-info`, not hand-written into responses.

---

### 3.2 `POST /api/v1/blueprint/generate` — Downstream LLM output

**Request**

```json
{
  "strategy_id": "7b1c6a0e-3f42-4c8e-9d52-1a5f0b9e2c11",
  "slot": { "day_of_week": 3, "hour_local": 20, "format": "carousel" },
  "topic": "5 mistakes beginners make in their first month at the gym",
  "offer_or_product": null,
  "language": "en",
  "tone": "educational"
}
```

| Field | Type | Constraints |
|-------|------|-------------|
| `strategy_id` | UUID | must exist; blueprint inherits goal, niche, platform, hook rules from it |
| `slot.format` | `FormatType` | must be one of the formats with `format_split` share ≥ floor in that strategy |
| `topic` | string | 3–280 chars; user-provided, treated as untrusted text (prompt-injection safe: placed in a delimited data field) |
| `language` | `en` \| `ar` | selects prompt template and hook extractor locale |
| `tone` | string | enum: `educational`, `inspirational`, `playful`, `direct`, `premium` |

**Response `200`**

```json
{
  "blueprint_id": "b5e2d9a4-0c1f-47a8-8f5e-3d9a7c61e0aa",
  "strategy_id": "7b1c6a0e-3f42-4c8e-9d52-1a5f0b9e2c11",
  "format": "carousel",
  "goal": "engagement_saves",
  "blueprint": {
    "post_objective": {
      "statement": "Teach beginners the five most common first-month mistakes so they save the post as a checklist.",
      "primary_metric": "saves"
    },
    "hook_3s": {
      "text": "5 gym mistakes that stall your first month",
      "char_count": 42,
      "word_count": 8,
      "features": { "hook_has_number": 1, "hook_has_question": 0, "hook_has_exclamation": 0 },
      "badge": "3-second hook"
    },
    "visual_body_pacing": [
      { "index": 1, "kind": "slide", "label": "Hook slide", "on_screen_text": "5 gym mistakes that stall your first month", "visual_direction": "Bold text on brand background, one clean focal image.", "duration_s": null },
      { "index": 2, "kind": "slide", "label": "Mistake 1", "on_screen_text": "…", "visual_direction": "…", "duration_s": null },
      { "index": 3, "kind": "slide", "label": "Mistake 2", "on_screen_text": "…", "visual_direction": "…", "duration_s": null },
      { "index": 4, "kind": "slide", "label": "Recap checklist", "on_screen_text": "…", "visual_direction": "…", "duration_s": null }
    ],
    "cta": {
      "type": "save",
      "text": "Save this checklist for your next workout.",
      "placement": "final_slide_and_caption"
    },
    "caption": "…",
    "hashtags": ["#fitnesstips", "#gymbeginner"]
  },
  "ml_rescore": {
    "draft_predicted_score": 0.79,
    "baseline_predicted_score": 0.52,
    "beats_baseline": true
  },
  "validation": {
    "numeric_guard_passed": true,
    "hook_rules_passed": ["hook_has_number_positive", "hook_length_band"],
    "hook_rules_failed": [],
    "cta_type_matches_goal": true,
    "attempts": 1,
    "used_fallback_template": false
  },
  "meta": { "request_id": "…", "model_version": "…", "feature_schema_hash": "…", "generated_at": "…" }
}
```

**LLM behavior contract**
1. **Input to LLM:** a JSON object with goal, platform, niche, selected format, `hook_rules` (text + thresholds), language, tone, topic. It does **not** receive predicted scores as editable text and is instructed not to output any statistic.
2. **Output constraints:** LLM must return JSON matching the `blueprint` schema; free text elsewhere is rejected.
3. **`numeric_guard`:** every digit sequence in `post_objective`, `cta`, and `caption` is checked; digits are allowed only if they appear in the user's `topic` or are list-count tokens in the hook (e.g., "5"). Any timing/percentage claim fails validation.
4. **Hook conformance:** the backend re-runs `hook_extractor` on `hook_3s.text`; failed rules trigger a retry with the failure reasons appended.
5. **CTA mapping:** `engagement_saves → save`; `audience_loyalty → share` or comment prompt; `reach_discovery → share`. Mismatch fails validation.
6. **Retries:** up to 2 retries; on continued failure, `fallback_templates.py` returns a deterministic blueprint with `used_fallback_template=true`.
7. **Pacing rules by format:** `reel` → 3–6 scenes with `duration_s` summing to 15–45 s; `carousel` → 5–10 slides; `static` → 1 image with caption structure.
8. **`ml_rescore`:** the hook/caption of the final draft is scored by the same ensemble (deterministic) and compared with the niche-median baseline for the slot. This is a sanity check, not a performance promise.

---

### 3.3 `POST /api/v1/scheduler/plan` — Calendar slot allocation

**Request**

```json
{
  "strategy_id": "7b1c6a0e-3f42-4c8e-9d52-1a5f0b9e2c11",
  "horizon": "weekly",
  "start_date": "2026-11-02",
  "posts_per_week": 5,
  "blueprint_ids": ["b5e2d9a4-0c1f-47a8-8f5e-3d9a7c61e0aa"],
  "constraints": {
    "min_gap_hours": 12,
    "max_posts_per_day": 1,
    "blackout_dates": ["2026-11-06"],
    "allowed_days": [0, 1, 2, 3, 4, 5, 6]
  }
}
```

| Field | Type | Constraints |
|-------|------|-------------|
| `horizon` | `weekly` \| `monthly` | monthly = 4 consecutive weeks from `start_date` (week-aligned) |
| `start_date` | date | must be ≥ today in `audience_timezone` |
| `posts_per_week` | int | 1–21 |
| `blueprint_ids` | UUID[] | optional; unassigned slots return `blueprint_id: null` for later generation |
| `constraints.min_gap_hours` | int | 0–72, default 12 |
| `constraints.max_posts_per_day` | int | 1–3, default 1 |

**Allocation algorithm (deterministic)**
1. `N = posts_per_week × weeks`.
2. Per-format counts via **largest-remainder** on `format_split × N`, guaranteeing each format gets ≥ 1 post whenever `N ≥ 3`.
3. Candidate pool = top windows per format from the strategy's persisted grid (not just top-k shown to the user).
4. Greedy assignment by descending `predicted_score`, rejecting slots that violate `min_gap_hours`, `max_posts_per_day`, blackout dates, or put more than 2 identical formats back-to-back.
5. Monthly horizon rotates through the next-best windows week to week to avoid saturating one hour.
6. Remaining unfilled slots fall back to next-best allowed windows; if impossible, response includes `unfilled_slots` with reason.

**Response `200`**

```json
{
  "schedule_id": "e0a1c3d2-9f4b-4a6e-8b77-5c2d1f0e9a33",
  "strategy_id": "7b1c6a0e-3f42-4c8e-9d52-1a5f0b9e2c11",
  "horizon": "weekly",
  "timezone": "Africa/Cairo",
  "slots": [
    {
      "slot_id": "s-0001",
      "scheduled_at_local": "2026-11-05T20:00:00+02:00",
      "scheduled_at_utc": "2026-11-05T18:00:00Z",
      "day_of_week": 3,
      "format": "carousel",
      "window_rank_source": 1,
      "predicted_score": 0.84,
      "blueprint_id": "b5e2d9a4-0c1f-47a8-8f5e-3d9a7c61e0aa",
      "status": "planned"
    }
  ],
  "summary": {
    "total_slots": 5,
    "target_split": { "reel": 0.22, "carousel": 0.61, "static": 0.17 },
    "achieved_split": { "reel": 0.20, "carousel": 0.60, "static": 0.20 },
    "split_max_abs_error": 0.03
  },
  "unfilled_slots": [],
  "export": { "ics_url": "/api/v1/scheduler/{schedule_id}/export.ics" },
  "publishing": { "mode": "manual_export", "auto_publish_enabled": false },
  "meta": { "request_id": "…", "model_version": "…", "feature_schema_hash": "…", "generated_at": "…" }
}
```

**Invariants:** no two slots violate `min_gap_hours`; `scheduled_at_local` honors DST for the timezone; `achieved_split` is reported honestly (rounding is expected at small N). Direct publishing to Instagram/TikTok is behind a `Publisher` interface that is **disabled in the MVP**; MVP delivers calendar + ICS/JSON export.

---

### 3.4 `POST /api/v1/feedback/log-actuals` — Phase 4 closed-loop logging

**Headers:** `Idempotency-Key: <uuid>` (required; repeated key returns the original response).

**Request**

```json
{
  "strategy_id": "7b1c6a0e-3f42-4c8e-9d52-1a5f0b9e2c11",
  "slot_id": "s-0001",
  "blueprint_id": "b5e2d9a4-0c1f-47a8-8f5e-3d9a7c61e0aa",
  "platform": "instagram",
  "published_at": "2026-11-05T20:04:00+02:00",
  "actuals": {
    "follower_count_at_publish": 12610,
    "reach": 9400,
    "views": 15200,
    "likes": 610,
    "comments": 42,
    "shares": 88,
    "saves": 233
  },
  "actuals_source": "manual",
  "observed_at": "2026-11-08T09:00:00+02:00"
}
```

| Field | Type | Constraints |
|-------|------|-------------|
| `slot_id` | string | must belong to a schedule of `strategy_id`; one actuals record per `(slot_id, observed_at window)` unless `observed_at` differs by ≥ 24 h (supports 24h / 72h / 7d snapshots) |
| `actuals.*` | int | all `≥ 0`; `reach` required for `reach_discovery`, `saves` required for `engagement_saves`, `shares` and `comments` required for `audience_loyalty` |
| `actuals_source` | `manual` \| `csv_import` \| `api_import` | provenance tag |
| `observed_at` | datetime | ≥ `published_at`; stored with maturity hours = `observed_at − published_at` |

**Response `200`**

```json
{
  "feedback_id": "f3c9d1a0-2e7b-4d58-9a1c-6b0e8d5f4c22",
  "strategy_id": "7b1c6a0e-3f42-4c8e-9d52-1a5f0b9e2c11",
  "maturity_hours": 61,
  "actual_scores": {
    "S_reach": 0.59,
    "S_save": 0.26,
    "S_loyalty": 0.27
  },
  "predicted_scores": {
    "primary_objective": "S_save",
    "predicted_score_normalized": 0.84
  },
  "residuals": {
    "primary_objective": "S_save",
    "actual_normalized": 0.71,
    "predicted_normalized": 0.84,
    "residual": -0.13,
    "within_p10_p90": true
  },
  "account_rollup": {
    "n_logged_posts": 7,
    "mean_residual": -0.04,
    "residual_std": 0.19
  },
  "training_eligibility": {
    "eligible_for_phase4_residual_learning": true,
    "reasons": []
  },
  "meta": { "request_id": "…", "model_version": "…", "feature_schema_hash": "…", "generated_at": "…" }
}
```

**Rules**
1. Actual scores use the **identical** formulas as training (imported from `ml_engine.preprocessing.target_builder`), then the same group normalization stats stored in the model artifact.
2. `residual = actual_normalized − predicted_normalized` for the strategy's primary objective; other objectives' actual scores are stored for future use.
3. Posts observed with maturity < 24 h are stored but marked `eligible_for_phase4_residual_learning=false`.
4. Logged actuals **never** feed live inference X (P3). They are consumed only by the Phase 4 residual-correction trainer, with `saves_source=observed` and `w=1.0`.

---

### 3.5 Persistence Schema (backend `db/models.py`)

| Table | Key columns |
|-------|-------------|
| `strategies` | `strategy_id` PK, `platform`, `business_niche`, `campaign_goal`, `follower_count_used`, `audience_timezone`, `model_version`, `feature_schema_hash`, `created_at` |
| `predictions` | `prediction_id` PK, `strategy_id` FK, `rank`, `day_of_week`, `hour_local`, `format`, `predicted_score`, `score_p10`, `score_p90`, `confidence_score` (stores the **full 504 grid**, not only top-k) |
| `strategy_payloads` | `strategy_id` FK, `format_split_json`, `family_importance_json`, `hook_rules_json`, `provenance_json` |
| `blueprints` | `blueprint_id` PK, `strategy_id` FK, `slot_json`, `topic`, `language`, `blueprint_json`, `validation_json`, `llm_model`, `prompt_version`, `created_at` |
| `schedules` | `schedule_id` PK, `strategy_id` FK, `horizon`, `start_date`, `constraints_json`, `summary_json` |
| `schedule_slots` | `slot_id` PK, `schedule_id` FK, `scheduled_at_utc`, `format`, `predicted_score`, `blueprint_id` FK nullable, `status` |
| `actuals` | `feedback_id` PK, `strategy_id` FK, `slot_id` FK, `observed_at`, `maturity_hours`, `actuals_json`, `actuals_source`, `idempotency_key` UNIQUE |
| `residuals` | `feedback_id` FK, `objective`, `actual_normalized`, `predicted_normalized`, `residual`, `within_p10_p90` |

---

## 4. Frontend Component Architecture & Design Tokens

### 4.1 Design Tokens

**Colors**

| Token | Hex | Usage |
|-------|-----|-------|
| `--av-bg-deep` | `#0B0F19` | App canvas (60%) |
| `--av-surface` | `#111827` | Cards, modules (60%) |
| `--av-border` | `#1F2937` | Dividers, card strokes |
| `--av-text` | `#F9FAFB` | Headings, primary data |
| `--av-text-muted` | `#9CA3AF` | Labels, metadata |
| `--av-blue` | `#2563EB` | Wave start (30%) |
| `--av-indigo` | `#6366F1` | Wave midpoint (30%) |
| `--av-violet` | `#9333EA` | Wave end (30%) |
| `--av-coral` | `#FF3366` | Accent (10%) — restricted use only |
| `--av-gradient` | `linear-gradient(135deg, #2563EB 0%, #6366F1 50%, #9333EA 100%)` | Headers, progress, active outlines |
| Light mode: `--av-l-bg` `#FFFFFF`, `--av-l-surface` `#F8FAFC`, `--av-l-border` `#E2E8F0`, `--av-l-text` `#0F172A`, `--av-l-text-2` `#64748B` | | Print, exported docs, marketing |

**Typography**

| Role | Font | Weight |
|------|------|--------|
| English headings and key metrics | Plus Jakarta Sans (fallback Inter) | 700–800 |
| English body | Inter | 400–500 |
| Arabic headings and body | Cairo (fallback Tajawal) | 600–700 |
| Formulas, timestamps, model telemetry, IDs | JetBrains Mono (fallback Fira Code) | 400–500 |

**Accessibility notes**
- White text on `#FF3366` has about 3.6:1 contrast: acceptable only for large/bold text (≥ 18.67px bold or ≥ 24px regular). Coral buttons use semibold labels at ≥ 18px, or `#0B0F19` label text (about 5.4:1) for smaller sizes.
- Never rely on color alone: heatmap cells expose values via tooltip and `aria-label`; the peak cell also gets an icon marker.
- Arabic locale sets `dir="rtl"`; use logical Tailwind utilities (`ms-*`, `me-*`, `ps-*`, `pe-*`) throughout.

### 4.2 The 60-30-10 Rule Applied Per View

| View / Component | 60% (dominant surface) | 30% (wave spectrum) | 10% (Neon Coral — allowed uses only) |
|------------------|------------------------|---------------------|--------------------------------------|
| **AppShell / SideNav** | `#0B0F19` canvas, `#111827` nav | Active tab underline and 3-step progress in gradient | Notification badge only |
| **StrategyForm** | Card `#111827`, border `#1F2937` | Focus rings and selected goal outline in gradient | **"Generate Strategy"** primary button |
| **TimingHeatmap** (7×24) | Card surface, empty cells `#1F2937` | Cell intensity scale blue → indigo → violet by `predicted_score` | **Single peak cell** (rank 1) marker; all other cells never coral |
| **TopWindowsList** | Card surface | Confidence meter fill in gradient | Rank-1 "peak" dot |
| **FormatSplitDonut** | Card surface | Three segments: blue, indigo, violet; 10% floor tick in muted text | None |
| **ImportanceBars** | Card surface | Bars filled with gradient, widths from SHAP shares | None |
| **HookRulesPanel** | Card surface | Rule icons and CI whiskers in indigo | **HookBadge** on each hook-related rule |
| **ProvenanceNotice** | Card surface | Info outline in blue | Warning badge only when severity = alert |
| **BlueprintCard** | Card surface | Section headers (Objective, Pacing, CTA) in gradient text | **3-Second Hook** badge; hook text underline accent |
| **PacingTimeline** | Card surface | Scene/slide nodes and connector in gradient | None |
| **ValidationStatus** | Card surface | Passed checks in blue/indigo | Failed-guard live alert badge |
| **PlanControls** | Card surface | Selectors and sliders in gradient | **"Auto-Schedule"** primary button |
| **WeekCalendar / MonthCalendar** | Canvas + card cells | Slot chips colored by format using blue / indigo / violet | Rank-1 peak slot marker |
| **ResidualChart** | Card surface | Predicted line indigo, actual line violet | Outlier (largest positive residual) point |
| **Marketing / PDF export (light mode)** | `#FFFFFF` / `#F8FAFC` | Gradient header strips, Slate text `#0F172A` | One CTA per page max |

**Hard rule:** large containers never receive raw gradient fills; gradients are limited to bars, borders, text accents, progress, and small shapes.

### 4.3 State & Data Flow (frontend)

- **Server state:** TanStack Query hooks per endpoint (`useRecommend`, `useBlueprint`, `useSchedulePlan`, `useLogActuals`).
- **Workflow state:** a small store holds `strategy_id`, selected slot, blueprint ids, and schedule id, so Steps 2 and 3 are driven by Step 1's persisted result.
- **Types:** `api/types.ts` is generated from the backend OpenAPI schema; no handwritten duplicates of response shapes.
- **Loading/empty/error:** every data component supports skeleton, empty, and error-envelope states.
- **Telemetry display:** `model_version`, `feature_schema_hash`, and request ids are shown in JetBrains Mono in a collapsible footer on each result page.

---

## 5. Step-by-Step Implementation Roadmap

Rule: **one phase per session; do not start the next until its checkpoint passes and you confirm.**

| Phase | Scope | Deliverables | Verification checkpoint (exit gate) |
|-------|-------|--------------|--------------------------------------|
| **0. Scaffold** | Repo skeleton, tooling | Tree from §1, `pyproject.toml`, Makefile, lint/type/test config, `data/schemas/unified_schema.yaml`, `constants.py` | `make lint test` runs green on empty suites; schema YAML loads; `FEATURE_COLUMNS` has exactly 18 entries. |
| **1. Ingestion & unified schema** | Tier A/B/C loaders, validator, niche assigner | `ingestion/*`, `unified_posts.parquet`, `manifest.json` | Schema validation passes; no blocked/synthetic source present; row counts per tier match manifest; UTC timestamps verified; niche assignment coverage and dropped-row rate reported. |
| **2. Preprocessing & features** | Local-tz time, cyclical features, hook extractor, targets | `preprocessing/*`, `features_*.parquet` (pre-calibration where possible) | Leakage test passes; cyclical test (hour 23 ~ hour 0) passes; hand-computed target rows match formulas; Arabic and English hook extraction fixtures pass. |
| **3. Calibration** | Hurdle saves + OLS reach on Tier A, applied to Tier C | `calibration/*`, `calibrated_posts.parquet` | Nested grouped-CV on Tier A beats naive baselines with bootstrap CIs reported; every calibrated row has `saves_source=calibrated` and `w=0.5`; calibration residual sigma stored; zero-rate fallback tested. |
| **4. Encoding & training** | OOF TE, 3 ensembles, bagging, quantile heads | `encoding/*`, `training/*`, artifacts + `model_card.json` | TE OOF property test passes; grouped CV by `account_id` shows no account in two folds; each model beats global-mean and niche-mean baselines (thresholds fixed after first run and recorded in the model card); observed-only holdout metrics reported separately from calibrated rows. |
| **5. Inference & explainability** | 504 grid, ranker, format mix, SHAP, hook rules | `inference/*`, `explain/*`, golden fixtures | Grid is exactly 504 and deterministic; `format_mix` property tests pass for random inputs (sum=1, all ≥ 0.10); SHAP family shares sum to 1; hook rules gated by CI; golden outputs frozen. |
| **6. Backend core + strategy API** | FastAPI app, schemas, DB, `/strategy/recommend` | `backend/app/*` (health, strategy), migrations | OpenAPI contract tests pass; invariants in §3.1 enforced; strategy and full grid persisted; p95 latency for recommend recorded. |
| **7. Blueprint service** | LLM client, prompts, validators, fallback, `/blueprint/generate` | `services/llm/*`, `blueprint_service.py` | With a mocked LLM: numeric_guard rejects injected statistics; hook conformance retry works; fallback triggers after 2 failures; `ml_rescore` present; Arabic and English both pass schema validation. Then one live-LLM smoke test. |
| **8. Scheduler service** | Allocation algorithm, ICS export, `/scheduler/plan` | `scheduler_service.py`, API route | Split adherence within rounding tolerance; min-gap and blackout constraints never violated; DST boundary and month rollover tests pass. |
| **9. Feedback logging** | Actuals, residuals, idempotency (`/feedback/log-actuals`) | `feedback_service.py`, tables | Duplicate `Idempotency-Key` returns identical response; residual math verified against hand calculation; maturity gating works. |
| **10. Frontend foundation** | Theme, tokens, fonts, API client, shell, brand components | `frontend/src/theme`, `components/ui`, `components/brand`, `layout` | Visual check of dark/light tokens; contrast checks pass per §4.1; RTL toggle works; generated API types compile. |
| **11. Frontend Step 1 (Strategy)** | Form, heatmap, windows, split, importances, hook rules | `components/strategy/*`, `StrategyPage` | Renders from live `/strategy/recommend`; coral appears only on CTA, hook badges, and peak cell; floor marker visible on split chart. |
| **12. Frontend Steps 2–3 (Blueprint & Scheduler)** | Blueprint studio, calendars | `components/blueprint/*`, `components/scheduler/*` | End-to-end happy path (strategy → blueprint → schedule) works in browser; validation status displays guard outcomes. |
| **13. Integration, hardening & demo** | E2E tests, docs, demo seeds, Docker | `docker-compose.yml`, `data/seeds/demo_requests.json`, README | `docker compose up` brings up full stack; scripted demo for each niche × goal completes; model card and provenance visible in UI. |
| **14. (Phase 4 prep, post-MVP)** | Residual learner scaffold | Offline job reading `actuals`/`residuals` | Not in MVP; gate: ≥ N matured posts per account (N set later) before any account-level correction is trained. |

---

## 6. Open Issues & Assumptions to Verify During Phase 1–3

| ID | Risk | Mitigation built into this spec |
|----|------|---------------------------------|
| R1 | **TikTok corpora do not carry a business-niche label.** | Rule-based `niche_assigner` with confidence flag; low-confidence rows excluded; coverage reported at Phase 1 gate. |
| R2 | **Tier A (119-post Insights set) likely has no timestamp and no format column.** It can calibrate counts but cannot teach timing or format effects. | Tier A used for calibration only. Verify columns at ingestion; if confirmed, format effects on calibrated Instagram saves are extrapolations, so the API returns `CALIBRATED_SAVES_FORMAT_EXTRAPOLATION` warnings and caps confidence for affected slots. |
| R3 | **Reach vs views mismatch:** Tier A may expose Impressions rather than Reach; TikTok exposes `play_count` (views). | Record `reach_proxy` flag; within-platform group normalization (D3) prevents cross-platform scale leakage. |
| R4 | **Calibration circularity:** calibrated saves derived from likes/comments, then `S_save` divides by likes. | Weight 0.5; metrics reported on observed-only holdout; calibration sigma propagated into interval widths. |
| R5 | **Small Tier A sample (n≈119)** risks overfit calibration. | Ridge regularization, nested grouped CV, bootstrap CIs, simple common-feature set. |
| R6 | **Posting-time effects confounded with account audience geography** (corpora are global). | Audience-timezone feature derivation (D2); document limitation in model card; Phase 4 feedback provides account-specific correction. |
| R7 | **Platform-specific format support:** TikTok carousels/photos have little data. | Per-format support threshold; sparse formats trigger confidence cap and warning rather than silent extrapolation. |
| R8 | **Data licensing** of public corpora and scraped metadata. | `data/README.md` records license and terms per source; live-pull limited to public data and rate limits. |

---

## 7. Definition of Done (MVP)

1. All four endpoints implemented and passing contract tests that enforce every invariant in §3.
2. No numeric recommendation anywhere is generated by an LLM (verified by `numeric_guard` tests).
3. Model card published per artifact with training data tiers, observed/calibrated shares, grouped-CV metrics, baselines, limitations (R1–R8).
4. Frontend honors the 60-30-10 rule (coral only in the permitted slots) and supports English and Arabic (RTL).
5. Every strategy and its full 504-slot grid is persisted, enabling Phase 4 residual learning without schema changes.
