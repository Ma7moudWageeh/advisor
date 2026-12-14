"""AdVisor Backend — Health & Model Telemetry Endpoints.

Reference: docs/04_system_architecture_and_specs.md §1 (health.py), §3.1.
"""

from datetime import datetime, timezone
from typing import Any, Dict
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.services.llm_client import (
    OpenAICompatibleLLMClient,
    get_llm_client,
)
from ml_engine.constants import GRID_TOTAL_CANDIDATES
from ml_engine.inference.predictor import StrategyPredictor

router = APIRouter(tags=["Health & Telemetry"])


@router.get("/health")
def get_health(
    db: Session = Depends(get_db),
    llm_client: OpenAICompatibleLLMClient = Depends(get_llm_client),
) -> Dict[str, Any]:
    """Basic health check verifying database, application, and LLM readiness."""
    db_status = "connected"
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        db_status = f"unhealthy: {str(exc)}"

    return {
        "status": "ok" if db_status == "connected" else "degraded",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "database": db_status,
        "llm_ready": llm_client.is_configured(),
    }


@router.get("/model-info")
def get_model_info() -> Dict[str, Any]:
    """Exposes registered active ML model telemetry, schema hash, and provenance."""
    bundle = StrategyPredictor.get_bundle()
    card = bundle.model_card

    return {
        "model_version": bundle.version,
        "feature_schema_hash": bundle.schema_hash,
        "candidate_grid_size": GRID_TOTAL_CANDIDATES,
        "data_provenance": card.get("data_provenance", {}),
        "evaluation_metrics": card.get("evaluation_metrics", {}),
        "objectives_registered": ["reach_discovery", "engagement_saves", "audience_loyalty"],
    }
