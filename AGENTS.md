# AdVisor — Multi-Agent Engineering Directives & Operating Rules (AGENTS.md)

> **Document Status:** Permanent Architectural Directives  
> **Authority Level:** Mandatory / Invariant  
> **Single Source of Truth:** `docs/04_system_architecture_and_specs.md` & `docs/02_brand_guidelines.md`  
> **Project Scope:** AdVisor — Smart Social Media Strategy Assistant  

---

## 1. System Identity & Mission

AdVisor is an enterprise-grade AI SaaS application that generates deterministic, data-backed social media publishing strategies, content blueprints, and automated schedules for Instagram and TikTok.

All agents, LLM assistants, and engineers operating within this repository must adhere strictly to these architectural, data, algorithmic, and design directives.

---

## 2. Binding Engineering Principles (P1 – P6)

| # | Principle | Core Mandate | Enforcement Mechanism |
|---|---|---|---|
| **P1** | **Code Calculates, AI Explains & Structures** | LLMs must **never** generate, estimate, optimize, or hallucinate quantitative metrics, optimal posting times/days, format percentages, or confidence scores. All quantitative optimization is deterministic via LightGBM models, 504-candidate grid search, and constrained softmax. LLMs receive read-only JSON payloads to write content blueprints. | `numeric_guard` validator in backend services strictly rejects any LLM output containing numbers not present in the input payload. |
| **P2** | **Real Data Only** | Synthetic datasets (e.g., randomly generated Kaggle CSVs) are strictly blocked from the training pipeline. Training uses verified Multi-Source Real Data Fusion across Tier A (Instagram Insights anchor), Tier B (TikTok open corpus), and Tier C (public Instagram metadata). | `schema_validator` rejects rows lacking registered `data_source`; CI tests grep manifests for prohibited sources. |
| **P3** | **Zero Data Leakage** | The predictor matrix $\mathbf{X}$ is strictly limited to the frozen 18 pre-publication features. Post-publication signals (`likes`, `comments`, `shares`, `saves`, `reach`, `impressions`, `views`) are strictly prohibited from entering $\mathbf{X}$. | `feature_builder.FEATURE_COLUMNS` is a frozen allow-list; automated unit test (`test_feature_leakage.py`) asserts no post-publication column can enter $\mathbf{X}$. |
| **P4** | **Three Independent Ensembles** | Maintain three distinct LightGBM models corresponding to the three campaign goals (`S_reach`, `S_save`, `S_loyalty`). Never combine them into a single blended objective. | Separate artifacts, separate target encoders, separate Optuna hyperparameters, and isolated training pipelines. |
| **P5** | **Data Provenance & Weighting** | Observed and calibrated records must retain explicit provenance and differential weights. Observed rows (Tier A, Tier B) receive `sample_weight = 1.0` and `saves_source = "observed"`. Calibrated rows (Tier C) receive `sample_weight = 0.5` and `saves_source = "calibrated"`. | Pipeline propagates `saves_source`, `reach_source`, `sample_weight`, and calibration sigma; API endpoints surface `data_provenance`. |
| **P6** | **Closed-Loop Logging** | Every strategy recommendation must log predictions and persist a `strategy_id` to database tables, including the entire 504-candidate grid, to support Phase 4 residual evaluation and continuous learning. | Database persistence in `strategies` and `predictions` inside `/strategy/recommend`; feedback loop logged via `/feedback/log-actuals`. |

---

## 3. Machine Learning & Feature Engineering Directives

### 3.1 The Frozen 18 Pre-Publication Features ($\mathbf{X}$)
The predictor matrix $\mathbf{X}$ must contain exactly these 18 features (allow-listed in `ml_engine/constants.py`):

1. `niche_te`: Smoothed Out-of-Fold (OOF) Target Encoding of `business_niche` ($m \in [10, 20]$).
2. `sin_hour`: $\sin(2\pi \cdot \text{hour}_{\text{local}} / 24.0)$ derived in local audience timezone (default: `Africa/Cairo`).
3. `cos_hour`: $\cos(2\pi \cdot \text{hour}_{\text{local}} / 24.0)$ derived in local audience timezone.
4. `sin_dow`: $\sin(2\pi \cdot \text{dow}_{\text{local}} / 7.0)$ where $0 = \text{Monday}, \dots, 6 = \text{Sunday}$.
5. `cos_dow`: $\cos(2\pi \cdot \text{dow}_{\text{local}} / 7.0)$.
6. `is_weekend`: Binary indicator ($1$ for Saturday & Sunday, $0$ otherwise).
7. `is_reel`: Binary format indicator.
8. `is_carousel`: Binary format indicator.
9. `is_static_image`: Binary format indicator.
10. `hook_length_chars`: Character length of the hook (first line/sentence, capped at 125 chars).
11. `hook_word_count`: Word count of the hook.
12. `hook_has_number`: Binary flag indicating presence of digits.
13. `hook_has_question`: Binary flag indicating presence of `?` or Arabic `؟`.
14. `hook_has_exclamation`: Binary flag indicating presence of `!`.
15. `total_caption_words`: Total word count in the full caption.
16. `hashtag_count`: Total number of hashtags.
17. `hashtag_density`: $\text{hashtag\_count} / \max(1, \text{total\_caption\_words})$.
18. `is_tiktok`: Platform indicator ($1$ for TikTok, $0$ for Instagram).

*Important:* During the 504-candidate grid search, hook and caption features are fixed to niche-platform medians (or the user's draft if provided), isolating timing and format effects.

### 3.2 Target Formulations & Group Normalization
Target formulas are deterministic and verbatim from the blueprint:
- **Reach & Discovery:**
  $$S_{\text{reach}} = \ln\left(1 + \frac{\text{Reach}}{\text{Followers} + 1.0}\right)$$
- **Engagement & Saves:**
  $$S_{\text{save}} = \frac{\text{Saves}}{\text{Likes} + \text{Saves} + 10.0}$$
- **Audience Loyalty:**
  $$S_{\text{loyalty}} = \frac{3.0 \cdot \text{Shares} + 2.0 \cdot \text{Comments}}{\text{Likes} + 10.0}$$

Before training, targets are converted to standardized z-scores within each `(platform, business_niche, follower_bucket)` cohort, where follower buckets are `<10k`, `10k–100k`, `100k–1M`, `>1M`.

### 3.3 Multi-Source Real Data Architecture
- **Tier A (Instagram Insights Anchor):** Real 119-post export with true saves, impressions, and reach. Used strictly to fit calibration models (hurdle saves model and ridge OLS reach model). Never used directly to learn timing or format effects.
- **Tier B (TikTok Open Corpus):** Verified public datasets (Shofo 50k, TikTok-200K, TikTok-10M subset). Maps `collect_count` $\to$ saves, `play_count` $\to$ reach proxy. Weight = 1.0, observed.
- **Tier C (Public Instagram Metadata):** Public influencer posts (Spanish influencers dataset, Apify archive, live-pull JSONL). Saves and reach are imputed using Tier A calibration; tagged with `saves_source = "calibrated"` and `sample_weight = 0.5`.

### 3.4 Inference Grid & Format Mix Optimization
- **Grid Evaluation:** 24 hours $\times$ 7 days $\times$ 3 formats = 504 candidates evaluated by $K = 10$ bagged LightGBM models + quantile heads ($P_{10}, P_{90}$).
- **Confidence Score:**
  $$\text{confidence\_score} = 0.6 \cdot (\text{top-}k\text{ frequency across } K \text{ bags}) + 0.4 \cdot (1 - \text{normalized } P_{10}\text{-}P_{90} \text{ width})$$
  Capped at $0.5$ if the slot's format has sparse training support on that platform.
- **Format Mix Split:**
  $$p_f = \text{floor} + (1 - 3 \cdot \text{floor}) \cdot \text{softmax}(z_f / T)$$
  with mandatory $\text{floor} \ge 0.10$ and $\sum p_f = 1.0$.

---

## 4. Brand & Design Tokens (The 60-30-10 Rule)

When writing frontend code (Tailwind, React, CSS), strictly adhere to `docs/02_brand_guidelines.md` and Section 4 of `docs/04_system_architecture_and_specs.md`.

```
┌────────────────────────────────────────────────────────────────────────┐
│  60% Canvas & Surfaces (Dominant Neutral Dark)                         │
│  • Canvas: #0B0F19 (--av-bg-deep)                                      │
│  • Cards/Panels: #111827 (--av-surface)                                │
│  • Borders/Dividers: #1F2937 (--av-border)                             │
│  • Text Primary: #F9FAFB (--av-text)                                   │
│  • Text Muted: #9CA3AF (--av-text-muted)                               │
├────────────────────────────────────────────────────────────────────────┤
│  30% Structural & Informational Spectrum (Wave Gradient)               │
│  • linear-gradient(135deg, #2563EB 0%, #6366F1 50%, #9333EA 100%)      │
│  • Royal Blue #2563EB | Electric Indigo #6366F1 | Vibrant Violet #9333EA│
│  • Active tabs, card outlines, timeline connectors, progress bars,     │
│    heatmap cell scale (blue->violet), SHAP bars, format segments.      │
├────────────────────────────────────────────────────────────────────────┤
│  10% High-Impact Accent (Neon Coral #FF3366)                           │
│  • STRICTLY RESERVED FOR:                                              │
│    1. Primary conversion CTAs: "Generate Strategy" & "Auto-Schedule"   │
│    2. "3-Second Hook" badge and hook underline accent                  │
│    3. Rank-1 peak data point (single peak heatmap cell, peak dots)     │
│    4. Live failure/alert badges                                        │
│  • NEVER use Neon Coral for general highlights, secondary buttons,     │
│    regular badges, or decorative gradients.                            │
└────────────────────────────────────────────────────────────────────────┘
```

### Typography Hierarchy & RTL Directives
- **English Headings & Key Metrics:** `Plus Jakarta Sans` (fallback `Inter`), font-weight 700–800.
- **English Body Text:** `Inter`, font-weight 400–500.
- **Arabic Typography:** `Cairo` (fallback `Tajawal`), font-weight 600–700. Full RTL support via `dir="rtl"` and Tailwind logical spacing utilities (`ms-*`, `me-*`, `ps-*`, `pe-*`).
- **Telemetry, Formulas & Timestamps:** `JetBrains Mono` (fallback `Fira Code`), font-weight 400–500.

---

## 5. Sequential Phased Implementation Roadmap

Development proceeds strictly sequentially through Phases 0 through 13. No phase may be marked complete without passing its verification checkpoint.

```mermaid
flowchart TD
    P0["Phase 0: Scaffolding & Tooling"] --> P1["Phase 1: Ingestion & Unified Schema"]
    P1 --> P2["Phase 2: Preprocessing & 18 Features"]
    P2 --> P3["Phase 3: Tier A Calibration"]
    P3 --> P4["Phase 4: Encoding & Training (3 Ensembles)"]
    P4 --> P5["Phase 5: Inference & Explainability (504 Grid)"]
    P5 --> P6["Phase 6: Backend Core & Strategy API"]
    P6 --> P7["Phase 7: Blueprint Service & numeric_guard"]
    P7 --> P8["Phase 8: Scheduler Service"]
    P8 --> P9["Phase 9: Feedback Logging & Residuals"]
    P9 --> P10["Phase 10: Frontend Foundation & Tokens"]
    P10 --> P11["Phase 11: Frontend Step 1 (Strategy UI)"]
    P11 --> P12["Phase 12: Frontend Steps 2-3 (Studio & Calendars)"]
    P12 --> P13["Phase 13: Integration, Hardening & Demo"]
    P13 -.-> P14["Phase 14: Post-MVP Residual Learning"]
```

### Phase Exit Gate Specifications

1. **Phase 0 (Scaffolding & Tooling):**
   - Deliverables: Repo skeleton from §1, `pyproject.toml`, `Makefile`, linters (`ruff`, `mypy`), `unified_schema.yaml`, `constants.py`.
   - Exit Gate: `make lint test` runs green; schema YAML loads cleanly; `FEATURE_COLUMNS` contains exactly 18 entries.
2. **Phase 1 (Ingestion & Unified Schema):**
   - Deliverables: Tier A/B/C loaders, `schema_validator.py`, `niche_assigner.py`, `unified_posts.parquet`, `manifest.json`.
   - Exit Gate: Schema validation passes; zero synthetic sources; row counts match manifest; UTC timestamps verified.
3. **Phase 2 (Preprocessing & Features):**
   - Deliverables: Timezone conversion, cyclical features, hook extractor (Arabic + English), `feature_builder.py`, `target_builder.py`.
   - Exit Gate: `test_feature_leakage.py` passes; cyclical adjacency verified (hour 23 ~ hour 0); target formulas match blueprint on manual test vectors.
4. **Phase 3 (Calibration):**
   - Deliverables: Hurdle model (logit + OLS) for saves, Ridge OLS for reach, `apply_calibration.py`, `calibrated_posts.parquet`.
   - Exit Gate: Nested grouped CV on Tier A beats naive baselines; all calibrated rows have `saves_source = "calibrated"` and `sample_weight = 0.5`.
5. **Phase 4 (Encoding & Training):**
   - Deliverables: Out-of-fold target encoding, 3 independent LightGBM ensembles, bagging ($K=10$), quantile heads ($P_{10}, P_{90}$), model cards.
   - Exit Gate: OOF target encoding test passes (no leakage); GroupKFold by `account_id` has zero fold overlap; models beat baseline metrics on observed-only holdout.
6. **Phase 5 (Inference & Explainability):**
   - Deliverables: 504-candidate grid search, window ranker, format mix optimizer ($\ge 0.10$ floor), TreeSHAP attribution, CI-gated hook rules.
   - Exit Gate: Candidate grid is deterministic and size 504; format mix sums to 1.0 with all $\ge 0.10$; SHAP families sum to 1.0; golden fixtures pass.
7. **Phase 6 (Backend Core & Strategy API):**
   - Deliverables: FastAPI application, DB models (SQLAlchemy/Alembic), `/strategy/recommend` endpoint, full 504-grid persistence.
   - Exit Gate: OpenAPI contract tests pass; all invariants enforced; full grid persisted in database; p95 latency documented.
8. **Phase 7 (Blueprint Service):**
   - Deliverables: Provider-agnostic LLM client, structured JSON output, `numeric_guard`, hook conformance validator, fallback templates, `/blueprint/generate`.
   - Exit Gate: Mocked LLM test verifies `numeric_guard` rejects hallucinated statistics; fallback triggers after $\le 2$ retries; Arabic and English blueprints validate.
9. **Phase 8 (Scheduler Service):**
   - Deliverables: Deterministic slot allocation algorithm (largest-remainder split, min-gap, format rotation), ICS export, `/scheduler/plan`.
   - Exit Gate: Split adherence verified within rounding limits; min-gap constraints never violated; DST boundaries and month rollovers pass.
10. **Phase 9 (Feedback Logging):**
    - Deliverables: `/feedback/log-actuals`, residual calculation, idempotency handler, residual persistence tables.
    - Exit Gate: Idempotent requests with identical `Idempotency-Key` return matching responses; residual math matches hand calculation; maturity gating enforced.
11. **Phase 10 (Frontend Foundation):**
    - Deliverables: Design tokens (`tokens.ts`), Tailwind preset, font loaders, API client, `AppShell`, brand components (`LogoMark`, `HookBadge`).
    - Exit Gate: Dark/light token contrast checks pass (§4.1); Arabic RTL layout renders correctly; generated TypeScript API types compile.
12. **Phase 11 (Frontend Step 1 — Strategy UI):**
    - Deliverables: `StrategyForm`, 7x24 `TimingHeatmap`, `TopWindowsList`, `FormatSplitDonut`, `ImportanceBars`, `HookRulesPanel`, `ProvenanceNotice`.
    - Exit Gate: End-to-end rendering from live `/strategy/recommend`; Neon Coral strictly limited to CTA, hook badges, and rank-1 peak cell; floor marker visible.
13. **Phase 12 (Frontend Streamlining, Feature-Flagged Shell & Automation Queue Exporter — ADR-01):**
    - Deliverables: Feature-flagged shell (`ENABLE_V2_STUDIO_UI=false`, `ENABLE_V2_SCHEDULER_UI=false`), `AutomationQueuePanel`, headless API indicator, queue JSON exporter.
    - Exit Gate: Feature flags toggle navigation smoothly; queue payload exports valid `strategy_id`, ranked slots, and format quotas; headless backend APIs remain 100% active; 60-30-10 governance passes.
14. **Phase 13 (Integration, Hardening & Demo):**
    - Deliverables: `docker-compose.yml`, demo seeds (`demo_requests.json`), end-to-end integration test suite, final README.
    - Exit Gate: Full stack spins up with `docker compose up`; automated demo script completes across all 4 niches and 3 goals; model card and provenance visible in UI.

---

## 6. Live Milestone Tracking (`TRACKING.md`)

- Every phase completion must be recorded in `TRACKING.md` located in the root workspace.
- The `TRACKING.md` file must document:
  1. Current active phase and overall progress percentage.
  2. Completion timestamp and git commit hash (or verification ID).
  3. Verification commands executed and test outputs (e.g. `pytest` summary).
  4. Any architectural notes or approved ADR deviations.
- Never advance to Phase $N+1$ without logging the successful completion of Phase $N$ in `TRACKING.md`.

---

## 7. ADR-01: Modular V1 Release & Future Automation Hooks (Non-Destructive)

- **v1.0 Core Scope:** Active Frontend UI concentrates exclusively on the ML Strategy Intelligence Dashboard + Automation & Queue Payload Exporter.
- **Headless Backend Invariant:** Backend endpoints (`/blueprint/generate`, `/scheduler/plan`, `/feedback/log-actuals`), database persistence models, migrations, and TypeScript contracts remain 100% intact, active, and covered by unit/contract tests.
- **v1.1 Automation Expansion:** Interactive Blueprint Studio and Calendar manual editing UIs are deferred to v1.1. Frontend routing hooks and component directories are preserved via feature flags (`ENABLE_V2_STUDIO_UI`, `ENABLE_V2_SCHEDULER_UI`).
