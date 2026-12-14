# Local Setup, Environment & Verification (`docs/SETUP_AND_TESTING.md`)

This guide walks through installing, configuring, running, and verifying **AdVisor** locally across `ml_engine/`, `backend/`, and `frontend/`.

---

## 1. Prerequisites

| Requirement | Minimum Version | Notes |
|:---|:---|:---|
| **Python** | `3.11+` | Tested on Python `3.11`–`3.13` (`pyproject.toml`) |
| **Node.js & npm** | `Node 18+` / `npm 9+` | Required for Vite 6 + React 18 frontend |
| **Groq API Key** *(Optional)* | — | Enables live LLM generation in Step 2 (Content Ideas). Without a key (`LLM_ENABLED=false`), AdVisor runs in 100% offline deterministic fallback mode. |
| **Docker & Docker Compose** *(Optional)* | `24+` | For single-command containerized startup (`docker compose up`) |

---

## 2. Step-by-Step Local Installation

### 2.1 Clone & Install Python Dependencies (`ml_engine` + `backend`)

All Python dependencies for both `ml_engine/` and `backend/` are defined centrally in [`pyproject.toml`](../pyproject.toml):

```bash
git clone https://github.com/Ma7moudWageeh/advisor.git
cd advisor

# Create and activate a virtual environment
python -m venv .venv
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

# Install AdVisor + dev tools (pytest, ruff, mypy)
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

### 2.2 Configure Backend Environment Variables

Copy `backend/.env.example` to `backend/.env` (never commit `backend/.env` to Git):

```bash
# Windows (PowerShell)
Copy-Item backend\.env.example backend\.env

# macOS / Linux
# cp backend/.env.example backend/.env
```

Edit `backend/.env` with your settings:

| Variable | Default | Description |
|:---|:---|:---|
| `DATABASE_URL` | `sqlite:///./advisor.db` | SQLAlchemy DB URL (SQLite local dev or PostgreSQL) |
| `DEFAULT_TIMEZONE` | `Africa/Cairo` | Default IANA timezone for audience local clock features |
| `ARTIFACT_DIR` | `ml_engine/artifacts` | Directory containing `latest_version.txt` and trained `.joblib` ensembles |
| `CORS_ORIGINS` | `["*"]` | Allowed CORS origins for the frontend |
| `LLM_ENABLED` | `false` | Set `true` to enable live Groq / OpenAI-compatible AI Content Director |
| `LLM_BASE_URL` | `https://api.groq.com/openai/v1` | Any OpenAI-compatible `/v1` base URL (Groq, OmniRoute, etc.) |
| `LLM_API_KEY` | *(empty)* | Your private Groq API key (kept strictly in `backend/.env`) |
| `LLM_MODEL` | `llama-3.3-70b-versatile` | Model ID served by your gateway |
| `LLM_TIMEOUT_SECONDS` | `60` | HTTP request timeout for LLM calls |
| `LLM_MAX_TOKENS` | `5000` | Maximum completion tokens for weekly plan generation |

> **Security Reminder:** `.gitignore` strictly excludes `.env`, `backend/.env`, `*.env.local`, and `*.db`. Only `.env.example` and `backend/.env.example` with safe placeholders are tracked in Git.

### 2.3 Install Frontend Dependencies

```bash
cd frontend
npm install
cd ..
```

---

## 3. Running AdVisor Locally

The trained LightGBM artifact bundle (`ml_engine/artifacts/v20261101_220213_3ff3cb/`) is tracked in the repository, so you can start the servers immediately without retraining.

### Terminal 1 — Start FastAPI Backend (`http://localhost:8000`)

```bash
python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload
```

Verify readiness:
- Health probe: `http://localhost:8000/api/v1/health`
- LLM probe: `http://localhost:8000/api/v1/llm/status`
- Interactive Swagger UI: `http://localhost:8000/api/v1/docs`

### Terminal 2 — Start React/Vite Frontend (`http://localhost:5173`)

```bash
cd frontend
npm run dev
```

Open **`http://localhost:5173`** in your browser.

### Optional — Docker Compose Full Stack

```bash
docker compose up --build
```
- Frontend (Nginx SPA): `http://localhost:3000`
- Backend API: `http://localhost:8000/api/v1/docs`

---

## 4. Verification & Test Suites

All verification commands below were executed against this release and confirmed green:

### 4.1 Python ML Engine & Backend Tests (`pytest`)

```bash
python -m pytest ml_engine/tests/ backend/tests/ -q
```

- **Verified Status:** **`91 passed, 0 failed`** across:
  - `ml_engine/tests/`: ingestion & synthetic-data blocking (P2), zero-leakage 18-feature contract (P3), calibration CV, GroupKFold & OOF target encoding (P4), 504-grid & format mix & TreeSHAP inference.
  - `backend/tests/`: strategy API & 504-grid DB persistence (P6), AI Content Director (`content-plan` + `calendar` + `automation/queue`), `numeric_guard` blueprint validation, deterministic scheduler & `.ics` export, idempotent feedback residuals, and end-to-end integration tests.

### 4.2 ML Diagnostics Inspector

```bash
# Windows (PowerShell)
$env:PYTHONPATH="."; python ml_engine/inspect_metrics.py

# macOS / Linux
# PYTHONPATH=. python ml_engine/inspect_metrics.py
```

### 4.3 Frontend Typecheck, Automated Exit-Gate Tests & Production Build

```bash
cd frontend
npm run typecheck   # tsc --noEmit -> 0 errors
npm test            # 3/3 exit-gate suites passed (WCAG contrast, 60-30-10 governance, RTL/i18n, Strategy & Consumer UX)
npm run build       # tsc && vite build -> clean production bundle in frontend/dist/
```

### 4.4 Code Quality & Static Typing (Optional)

```bash
python -m ruff check ml_engine backend
python -m mypy ml_engine backend
```

---

## 5. Troubleshooting

| Symptom | Cause | Fix |
|:---|:---|:---|
| `ModuleNotFoundError: No module named 'ml_engine'` | Running a script directly without repo root on `PYTHONPATH` | Run via `python -m ml_engine.training.train_all` or set `PYTHONPATH=.` from the repository root. |
| Step 2 (Content Ideas) generates deterministic fallback posts instead of Groq output | `LLM_ENABLED=false`, missing `LLM_API_KEY`, or unreachable gateway | Set `LLM_ENABLED=true`, configure `LLM_BASE_URL=https://api.groq.com/openai/v1` and `LLM_API_KEY` in `backend/.env`, restart uvicorn, and check `GET /api/v1/llm/status`. |
| Frontend displays connection banner / sample strategy | Backend is not running on port `8000` | Start `uvicorn backend.app.main:app --port 8000` (or set `VITE_API_URL` in `frontend/.env.local`). |
| SQLite schema mismatch after pulling new models | Stale local `advisor.db` | Stop uvicorn, delete local `advisor.db`, and restart uvicorn (`Base.metadata.create_all()` recreates tables automatically). |
