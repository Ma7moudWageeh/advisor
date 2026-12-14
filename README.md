# AdVisor: AI Social Media Strategy & Content Assistant

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![FastAPI](https://img.shields.io/badge/FastAPI-REST%20API-009688?logo=fastapi&logoColor=white)](backend/)
[![LightGBM](https://img.shields.io/badge/LightGBM-3%20Objective%20Ensembles-2563EB)](ml_engine/)
[![React 18 + TypeScript](https://img.shields.io/badge/React%2018-TypeScript%20%7C%20Vite-61DAFB?logo=react&logoColor=black)](frontend/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind%20CSS-EN%20%2F%20AR%20RTL-38BDF8?logo=tailwindcss&logoColor=white)](frontend/)
[![Groq OpenAI-Compatible](https://img.shields.io/badge/Groq%20API-AI%20Content%20Director-F55036)](backend/app/services/content_director_service.py)
[![SQLite / SQLAlchemy](https://img.shields.io/badge/SQLite-SQLAlchemy%202.0-003B57?logo=sqlite&logoColor=white)](backend/app/db/models.py)

**AdVisor** is a full-stack AI social media strategy and content assistant for **Instagram** and **TikTok**. It replaces posting-time guesswork and generic AI prompts with a strict architectural split: **deterministic LightGBM ensembles calculate optimal publishing windows and format mixes**, while a **Groq-backed AI Content Director fuses those ML outputs with your brand brief** into editable, bilingual (English & Arabic RTL) weekly content plans and visual calendars.

---

## Overview & Problem Solved

Small businesses, creators, and marketing teams typically struggle with two failure modes:
1. **Guessing when and what format to post**, or relying on LLMs to invent "best posting times" with zero statistical grounding.
2. **Disconnected creative workflows** where strategy charts sit separate from ready-to-publish scripts, captions, and weekly schedules.

AdVisor solves both inside a calm **3-step consumer workflow**:
- **Code Calculates (Deterministic ML):** Three independent bagged LightGBM ensembles (`K = 10` bags + `P10`/`P90` quantile heads) score every slot in a **504-candidate weekly grid** (`7 days × 24 hours × 3 formats`), optimize a diversity-floored format split ($\ge 10\%$ per format), and explain what drives performance via **TreeSHAP**.
- **AI Explains & Directs (Generative LLM):** The **AI Content Director** takes the ML-selected time slots, format quotas, and your optional strategic brief (`brand_brief`) to generate 5–7 unique, format-faithful 4-part blueprints (`Objective`, `3-Second Hook`, `Visual Body`, `CTA` + caption & hashtags) with automatic uniqueness/format validation, targeted repair, and offline fallback.

---

## Key Features

- **Step 1: Best Times (Deterministic Strategy Optimizer):** Select platform (`Instagram` / `TikTok`), business niche (`E-Commerce`, `B2B SaaS`, `Fitness`, `Creators`), campaign goal (`Reach & Discovery`, `Engagement & Saves`, `Audience Loyalty`), follower count, and local timezone to inspect Top 5 peak windows, an interactive 7×24 activity heatmap, recommended format mix donut, and TreeSHAP impact drivers.
- **Step 2: Content Ideas (AI Content Studio):** Fuse ML timing/format slots with a custom brand brief to generate 5–7 unique weekly posts via Groq (OpenAI-compatible API). Edit any field inline, regenerate individual posts with custom feedback without disturbing sibling posts, copy ready-to-post captions, and approve posts to the calendar.
- **Step 3: Visual Calendar & Multi-Platform Export:** Inspect your weekly plan in Grid or List view, filter by platform (`All`, `Instagram`, `TikTok`), reschedule days/hours or cross-post (`Both`), and export a structured multi-platform publishing queue (`advisor-weekly-schedule.json`) or RFC-5545 `.ics` calendar.
- **Full Bilingual English + Arabic (RTL) UX:** One-click language switching with automatic `dir="rtl"` / `dir="ltr"` flipping, logical CSS spacing, localized 12-hour times, and native Arabic (`Cairo`) + English (`Plus Jakarta Sans` / `Inter`) typography.
- **Zero-Leakage Real-Data ML Pipeline:** 3-tier real-data fusion (Instagram Insights calibration anchor + TikTok corpus + calibrated public Instagram metadata), frozen 18 pre-publication features, `AccountGroupKFold` validation, and closed-loop residual logging (`91` passing Python tests + `3/3` passing frontend exit-gate suites).

---

## High-Level Architecture

```mermaid
flowchart LR
    UI["React 18 + Vite Frontend<br/>EN / AR (RTL)<br/>Best Times -> Content Ideas -> Calendar"]
    API["FastAPI REST API<br/>(/api/v1)"]
    ML["Deterministic ML Engine<br/>LightGBM (3 Ensembles x 10 Bags)<br/>504-Slot Grid + P10/P90 + TreeSHAP"]
    LLM["AI Content Director<br/>Groq OpenAI-Compatible Client<br/>Format/Uniqueness Guard + Fallback"]
    DB[("SQLite / SQLAlchemy<br/>Strategies, 504 Grids,<br/>Content Plans & Calendar")]

    UI <--> API
    API --> ML
    API --> LLM
    API <--> DB
    LLM -. reads ML slots & quotas .-> DB
```

---

## Project Structure

```text
advisor/
├── ml_engine/                  # Deterministic ML pipeline (ingestion, calibration, LightGBM, TreeSHAP)
│   ├── ingestion/              # Tier A/B/C loaders, niche lexicon assigner, P2 schema validator
│   ├── preprocessing/          # Timezone cyclical features, EN/AR hook extractor, targets, cohort Z-scores
│   ├── calibration/            # Tier A Hurdle saves & Ridge reach calibration + CV evaluator
│   ├── encoding/               # Smoothed Out-of-Fold target encoder
│   ├── training/               # AccountGroupKFold, 3 independent K=10 ensembles + P10/P90 quantiles
│   ├── inference/              # 504-candidate grid, window ranker, constrained format mix, hook rules
│   ├── explain/                # Native LightGBM TreeSHAP feature-family attribution
│   ├── artifacts/              # Active versioned model registry (v20261101_220213_3ff3cb)
│   └── tests/                  # ML unit, calibration, leakage, and inference tests
├── backend/                    # FastAPI REST API, AI Content Director, SQLAlchemy persistence
│   ├── app/api/v1/             # health, llm, strategy, content_plan, calendar, blueprint, scheduler, feedback
│   ├── app/services/           # ContentDirectorService, OpenAICompatibleLLMClient, numeric_guard, ICS
│   ├── app/db/                 # SQLAlchemy models (Strategy, Prediction, ContentPlan, ScheduledPost, etc.)
│   ├── .env.example            # Safe backend environment template (copy to backend/.env)
│   └── tests/                  # Backend API, Content Director, scheduler, feedback & E2E tests
├── frontend/                   # React 18 + TypeScript + Vite + Tailwind CSS consumer SPA
│   └── src/
│       ├── pages/              # Step 1: StrategyPage.tsx
│       ├── components/studio/  # Step 2: ContentStudio.tsx
│       ├── components/calendar/# Step 3: ContentCalendar.tsx
│       ├── components/strategy/# Heatmap, TopWindowsList, FormatSplitDonut, ImportanceBars
│       ├── i18n/               # Bilingual EN/AR dictionary & RTL LocaleProvider
│       └── api/                # Typed FastAPI client & TypeScript contracts
├── data/                       # Unified schema, niche lexicons, Tier A raw CSVs & processed manifests
├── docs/                       # Complete technical documentation hub
├── pyproject.toml              # Unified Python dependencies & tooling config
├── docker-compose.yml          # Full-stack Docker orchestration
└── Makefile                    # Convenience targets (setup, lint, test, ingest, train, serve)
```

---

## Quick Start

Run AdVisor locally in under 2 minutes (active LightGBM artifacts are bundled, so no retraining is needed to start):

```bash
# 1. Install Python dependencies (ml_engine + backend)
python -m venv .venv
.\.venv\Scripts\Activate.ps1        # macOS/Linux: source .venv/bin/activate
python -m pip install -e ".[dev]"

# 2. Configure backend environment (optional: add Groq API key for live AI Content Studio)
Copy-Item backend\.env.example backend\.env   # macOS/Linux: cp backend/.env.example backend/.env

# 3. Start FastAPI backend on http://localhost:8000
python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload
```

In a second terminal, launch the React/Vite frontend:

```bash
cd frontend
npm install
npm run dev
```

Open **`http://localhost:5173`** (API Swagger docs: **`http://localhost:8000/api/v1/docs`**).

---

## Documentation Hub

| Document | Description |
|:---|:---|
| [`docs/DATA_SOURCES.md`](docs/DATA_SOURCES.md) | 3-tier real-data fusion sources (Tier A/B/C), provenance weights, cleaning/calibration pipeline, and scaling instructions |
| [`docs/ML_TRAINING_AND_EVALUATION.md`](docs/ML_TRAINING_AND_EVALUATION.md) | Multi-objective LightGBM architecture, frozen 18 features, `AccountGroupKFold` validation, and verified CV metrics |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | End-to-end system diagram, deterministic ML vs. LLM Content Director separation, SQLite schema, and EN/AR RTL UX |
| [`docs/API_REFERENCE.md`](docs/API_REFERENCE.md) | Complete FastAPI endpoint reference with request/response contracts and copy-paste `curl` examples |
| [`docs/SETUP_AND_TESTING.md`](docs/SETUP_AND_TESTING.md) | Prerequisites, `.env` setup, Docker launch, test suite verification (`91` Python tests + frontend build), and troubleshooting |

Additional original design artifacts remain preserved in `docs/` (`01_project_proposal.md`, `02_brand_guidelines.md`, `03_ml_data_blueprint.md`, `04_system_architecture_and_specs.md`).

---

## Demo Video

> **[Watch the AdVisor End-to-End Walkthrough Demo](#)** *(Placeholder: replace `#` with the final YouTube / Loom / Drive demo link once uploaded)*
