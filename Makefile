# ==============================================================================
# AdVisor Makefile
# ==============================================================================

.PHONY: help setup lint test test-e2e ingest train serve clean docker-build docker-up docker-down

PYTHON ?= python

help:
	@echo "Available commands:"
	@echo "  make setup        - Install project dependencies"
	@echo "  make lint         - Run ruff linter and mypy type checks"
	@echo "  make test         - Run all pytest test suites"
	@echo "  make test-e2e     - Run end-to-end integration and demo seeds test suite"
	@echo "  make ingest       - Run ingestion pipeline for Tier A, B, and C"
	@echo "  make train        - Train 3 independent ensembles (reach, saves, loyalty)"
	@echo "  make serve        - Start FastAPI development server"
	@echo "  make docker-build - Build Docker images for backend and frontend"
	@echo "  make docker-up    - Launch full stack via docker compose"
	@echo "  make docker-down  - Stop and remove docker containers"
	@echo "  make clean        - Clean cache, bytecode, and temp files"

setup:
	$(PYTHON) -m pip install --upgrade pip
	$(PYTHON) -m pip install -e ".[dev]"

lint:
	$(PYTHON) -m ruff check ml_engine backend
	$(PYTHON) -m mypy ml_engine backend

test:
	$(PYTHON) -m pytest ml_engine/tests backend/tests -v

test-e2e:
	$(PYTHON) -m pytest backend/tests/test_e2e_integration.py -v -s

ingest:
	$(PYTHON) -m ml_engine.ingestion.schema_validator

train:
	$(PYTHON) -m ml_engine.training.train_all

serve:
	$(PYTHON) -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload

docker-build:
	docker compose build

docker-up:
	docker compose up -d

docker-down:
	docker compose down

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
