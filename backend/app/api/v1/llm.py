"""AdVisor Backend — LLM Gateway Status & Readiness Endpoints."""

from typing import Optional
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from backend.app.services.llm_client import (
    OpenAICompatibleLLMClient,
    get_llm_client,
)

router = APIRouter(prefix="/llm", tags=["LLM Gateway"])


class LLMStatusResponse(BaseModel):
    """Connectivity and configuration probe payload for the external LLM gateway."""

    configured: bool
    reachable: bool
    base_url: str
    model: str
    error: Optional[str] = None


@router.get("/status", response_model=LLMStatusResponse)
async def get_llm_status(
    llm_client: OpenAICompatibleLLMClient = Depends(get_llm_client),
) -> LLMStatusResponse:
    """Probes the configured OpenAI-compatible gateway (`GET /models`)."""
    status_payload = await llm_client.check_connection()
    return LLMStatusResponse(**status_payload)
