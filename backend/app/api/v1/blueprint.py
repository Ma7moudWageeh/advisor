"""AdVisor Backend — Blueprint API Endpoints.

Implements POST /api/v1/blueprint/generate and GET /api/v1/blueprint/{blueprint_id}.
Reference: docs/04_system_architecture_and_specs.md §3.2.
"""

from typing import Any, Dict
import uuid
from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.core.errors import NotFoundError
from backend.app.db.session import get_db
from backend.app.repositories.blueprint_repository import BlueprintRepository
from backend.app.schemas.blueprint import (
    BlueprintGenerateRequest,
    BlueprintGenerateResponse,
)
from backend.app.services.blueprint_service import BlueprintService

router = APIRouter(prefix="/blueprint", tags=["Blueprint"])


@router.post(
    "/generate",
    response_model=BlueprintGenerateResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate high-converting content blueprint with guard validation",
)
def generate_blueprint(
    request: BlueprintGenerateRequest,
    db: Session = Depends(get_db),
    x_request_id: str = Header(default=None, alias="X-Request-ID"),
) -> BlueprintGenerateResponse:
    """Invokes LLM with prompt injection safeguards, validates guards, and rescores."""
    req_id = x_request_id or str(uuid.uuid4())
    service = BlueprintService()
    try:
        response = service.generate(
            request=request,
            db=db,
            request_id=req_id,
        )
        return response
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Blueprint generation failed: {str(exc)}",
        )


@router.get(
    "/{blueprint_id}",
    summary="Retrieve previously generated blueprint",
)
def get_blueprint(
    blueprint_id: str,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Retrieves blueprint record by its primary key UUID."""
    record = BlueprintRepository.get_blueprint_by_id(db, blueprint_id)
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Blueprint '{blueprint_id}' not found.",
        )

    return {
        "blueprint_id": record.blueprint_id,
        "strategy_id": record.strategy_id,
        "slot": record.slot_json,
        "topic": record.topic,
        "language": record.language,
        "blueprint": record.blueprint_json,
        "validation": record.validation_json,
        "llm_model": record.llm_model,
        "prompt_version": record.prompt_version,
        "created_at": record.created_at.isoformat(),
    }
