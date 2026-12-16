# AdVisor: AI Social Media Strategy & Content Assistant

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![FastAPI](https://img.shields.io/badge/FastAPI-REST%20API-009688?logo=fastapi&logoColor=white)](backend/)
[![LightGBM](https://img.shields.io/badge/LightGBM-3%20Objective%20Ensembles-2563EB)](ml_engine/)
[![React 18 + TypeScript](https://img.shields.io/badge/React%2018-TypeScript%20%7C%20Vite-61DAFB?logo=react&logoColor=black)](frontend/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind%20CSS-EN%20%2F%20AR%20RTL-38BDF8?logo=tailwindcss&logoColor=white)](frontend/)
[![Docker Compose](https://img.shields.io/badge/Docker-Compose%20Ready-2496ED?logo=docker&logoColor=white)](docker-compose.yml)
[![Groq OpenAI-Compatible](https://img.shields.io/badge/Groq%20API-AI%20Content%20Director-F55036)](backend/app/services/content_director_service.py)

**AdVisor** is a full-stack bilingual (English & Arabic RTL) AI social media strategy and content planning assistant for **Instagram** and **TikTok**. It replaces posting-time guesswork and generic AI prompts with a strict architectural boundary: **deterministic LightGBM ensembles calculate optimal publishing windows and format mixes**, while a **Groq-backed AI Content Director fuses those ML outputs with your brand brief** into ready-to-execute weekly content plans and visual calendars.

---

## Live Working Demo & Product Walkthrough

| Resource | Link | Status |
| :--- | :--- | :--- |
| **Live Web App** | **[https://advisor-beryl.vercel.app](https://advisor-beryl.vercel.app)** | Live on Vercel (React 18 + Vite) |
| **Live Backend API & Swagger Docs** | **[https://advisor-api-pink.vercel.app/api/v1/docs](https://advisor-api-pink.vercel.app/api/v1/docs)** | Live on Vercel Python (FastAPI + LightGBM + TreeSHAP) |
| **Live Backend Health Probe** | **[https://advisor-api-pink.vercel.app/api/v1/health](https://advisor-api-pink.vercel.app/api/v1/health)** | `200 OK` |
| **Product Demo Video (YouTube)** | **[https://youtu.be/4x60KH0zO2I](https://youtu.be/4x60KH0zO2I)** | Full End-to-End Walkthrough |

---

## Overview & Problem Solved

Solo creators, freelance social media managers, and agency content teams waste hours every week facing two broken workflows:
1. **Guessing when and what format to post**, or relying on generic chatbots that hallucinate posting times with zero statistical backing.
2. **Fragmented tools** where timing analytics sit completely disconnected from ready-to-shoot scripts, captions, hashtags, and weekly calendars.

AdVisor unifies both inside a calm **3-step bilingual workflow**:
- **Code Calculates (Deterministic ML):** Three independent bagged LightGBM ensembles (`K = 10` bags + `P10`/`P90` quantile heads) score every slot in a **504-candidate weekly grid** (`7 days x 24 hours x 3 formats`), optimize a diversity-floored format split (`>= 10%` per format), and explain performance drivers via **TreeSHAP**.
- **AI Directs & Structures (Generative LLM):** The **AI Content Director** fuses the ML-selected time slots, format quotas, and your optional strategic brief (`brand_brief`) into 5 to 7 unique, format-faithful 4-part blueprints (`Objective`, `3-Second Hook`, `Visual Body`, `CTA`, plus `Caption` and `Hashtags`) with automatic uniqueness/format validation, targeted repair, and offline fallback.

---

## Core Features

- **Step 1: Best Times & Format Mix (Deterministic ML Strategy):** Select platform (`Instagram` / `TikTok`), niche (`E-Commerce`, `B2B SaaS`, `Fitness`, `Creators`), campaign goal (`Reach & Discovery`, `Engagement & Saves`, `Audience Loyalty`), follower count, and audience timezone to inspect Top 5 peak windows, an interactive 7x24 activity heatmap, recommended format mix donut, and TreeSHAP driver impact bars.
- **Step 2: Content Ideas (AI Content Studio):** Combine ML timing/format outputs with an optional brand brief to generate 5 to 7 unique weekly posts in English or Arabic. Edit any field inline, regenerate individual posts with custom feedback without disturbing sibling posts, copy captions in one click, and mark posts as ready.
- **Step 3: Visual Content Calendar & Multi-Platform Export:** Inspect scheduled posts in 7-day Grid or List view, filter by platform (`All`, `Instagram`, `TikTok`), reschedule days/hours or cross-post (`Instagram + TikTok`), copy a plain-text weekly summary, or download a structured multi-platform publishing queue (`advisor-weekly-schedule.json`) and RFC-5545 `.ics` calendar.
- **Native English & Arabic (RTL) Experience:** One-click language switching dynamically updates `dir="rtl"` / `dir="ltr"`, logical Tailwind spacing, localized 12-hour timestamps, and Arabic (`Cairo`) / English (`Plus Jakarta Sans`, `Inter`) typography.
- **Zero-Leakage Real-Data ML Pipeline:** Trained strictly on 3-tier real social data (Tier A Instagram Insights anchor + Tier B TikTok corpus + calibrated Tier C public Instagram metadata), frozen 18 pre-publication features, `AccountGroupKFold` validation, and closed-loop residual logging.

---

## Product Screenshots

### Step 1: Best Times & Format Mix (LightGBM 504-Slot Grid & 7x24 Heatmap)
![AdVisor Step 1: Best Times and Format Mix](docs/screenshots/step1_best_times.png)

### Step 2: Content Studio (AI 4-Part Weekly Blueprints, Inline Edit & Approval)
![AdVisor Step 2: Content Studio](docs/screenshots/step2_content_studio.png)

### Step 3: Content Calendar (7-Day Visual Schedule, Platform Filters & Export)
![AdVisor Step 3: Content Calendar](docs/screenshots/step3_content_calendar.png)

---

## Architecture Overview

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

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the complete system architecture, database schema, and ML/LLM separation design.

---

## Installation & Running Instructions

Trained LightGBM artifacts (`ml_engine/artifacts/v20261101_220213_3ff3cb/`) are bundled in the repository, so AdVisor starts immediately with zero retraining required.

### Option 1: One-Command Docker Compose (Recommended)

Requires Docker and Docker Compose v2+.

```bash
# Clone the repository
git clone https://github.com/Ma7moudWageeh/advisor.git
cd advisor

# Optional: export Groq API key for live LLM generation (otherwise offline deterministic fallback runs automatically)
# Windows (PowerShell): $env:LLM_ENABLED="true"; $env:LLM_API_KEY="your_groq_api_key"
# macOS / Linux:        export LLM_ENABLED=true LLM_API_KEY=your_groq_api_key

# Build and start Backend (port 8000) + Nginx Frontend SPA (port 3000)
docker compose up --build
```

- **Frontend UI:** `http://localhost:3000`
- **Backend API & Swagger UI:** `http://localhost:8000/api/v1/docs`
- **Health Probe:** `http://localhost:8000/api/v1/health`

To stop containers cleanly:
```bash
docker compose down
```

### Option 2: Manual Local Setup

#### 1. Backend & ML Engine (`Python 3.11+`)
```bash
# Create and activate a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1        # macOS / Linux: source .venv/bin/activate

# Install reproducible dependencies
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
# Optional dev tools (pytest, ruff, mypy):
# python -m pip install -e ".[dev]"

# Configure backend environment (optional: add Groq API key for live AI Content Studio)
Copy-Item backend\.env.example backend\.env   # macOS / Linux: cp backend/.env.example backend/.env

# Start FastAPI backend on http://localhost:8000
python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload
```

#### 2. Frontend SPA (`Node.js 18+`)
In a second terminal:
```bash
cd frontend
npm install
npm run dev
```

Open **`http://localhost:3000`** in your browser (Vite automatically proxies `/api` requests to `http://localhost:8000`).

---

## Verification & Testing

```bash
# 1. Run Python ML Engine & Backend test suites (91 tests)
python -m pytest ml_engine/tests/ backend/tests/ -q

# 2. Run Frontend TypeScript check, exit-gate tests, and production build
cd frontend
npm run typecheck
npm test
npm run build
```

---

## Business Model Canvas (BMC)

Download or view the finalized official English Business Model Canvas: **[`docs/AdVisor_BMC.pdf`](docs/AdVisor_BMC.pdf)**

![AdVisor Official Business Model Canvas](docs/AdVisor_BMC.png)

- **B2C (Freelancers & Solo Creators):** Self-service Freemium Starter Tier and flexible standalone plans (monthly or every 2 months). B2C freelancers and solo creators use AdVisor normally as a standard SaaS tool with **no requirement to share historical page Access Tokens** for model training.
- **B2B (Marketing Agencies & Companies):** Quarterly (3-month minimum) or annual team contracts with dedicated onboarding. **Historical Access Token data collection** (anonymized and aggregated with consent) applies to B2B marketing agencies to power tailored agency intelligence and ongoing ML retraining.
- **Decoupled LLM Billing:** External LLM API consumption is billed separately from the base subscription (via Usage Credits or BYOK) to protect SaaS gross margins.

---

## Documentation Index

| Document | Description |
| :--- | :--- |
| [`docs/AdVisor_Proposal.pdf`](docs/AdVisor_Proposal.pdf) | Formal Project Proposal PDF (problem, 3-step solution, scope, competitors, 4-phase roadmap) |
| [`docs/AdVisor_Presentation.pdf`](docs/AdVisor_Presentation.pdf) | Executive 10-slide 16:9 Project Presentation Deck (architecture, ML benchmarks, live verification, BMC, roadmap) |
| [`docs/AdVisor_BMC.pdf`](docs/AdVisor_BMC.pdf) | Official English Business Model Canvas (PDF) ([PNG Preview](docs/AdVisor_BMC.png)) |
| [`docs/MARKET_READINESS.md`](docs/MARKET_READINESS.md) | Value proposition, competitor comparison, B2C/B2B freemium & decoupled AI business model, and known limitations |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | End-to-end architecture diagram, deterministic ML vs. LLM separation, SQLAlchemy schema, and EN/AR RTL UX |
| [`docs/USER_GUIDE.md`](docs/USER_GUIDE.md) | Complete end-user walkthrough for Step 1 (Best Times), Step 2 (Content Studio), Step 3 (Calendar), and error handling |
| [`docs/API_DOCUMENTATION.md`](docs/API_DOCUMENTATION.md) | Complete FastAPI endpoint reference (all 20 routes), request/response JSON contracts, error codes, and Swagger `/docs` |
| [`docs/ML_TRAINING_AND_EVALUATION.md`](docs/ML_TRAINING_AND_EVALUATION.md) | Multi-objective LightGBM ensembles, frozen 18 pre-publication features, `AccountGroupKFold`, and verified CV metrics |
| [`docs/DATA_SOURCES.md`](docs/DATA_SOURCES.md) | 3-tier real-data fusion sources (Tier A/B/C), provenance weighting, cleaning/calibration pipeline, and scaling guide |
| [`docs/SETUP_AND_TESTING.md`](docs/SETUP_AND_TESTING.md) | Environment configuration, Docker & local setup, verification commands, and troubleshooting |

---

## Author

**AdVisor** is an **individual (solo) project** designed, engineered, and documented end-to-end by **Mahmoud Wageeh** (Senior Computer Science Student, Faculty of Computer & Information Sciences, Mansoura University). Every layer of the repository, including the 3-tier real-data ML pipeline (`ml_engine/`), FastAPI backend and AI Content Director (`backend/`), bilingual EN/AR RTL React frontend (`frontend/`), cloud deployment, and technical documentation (`docs/`), was authored by a single contributor.
