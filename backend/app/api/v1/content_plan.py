"""AdVisor Backend — AI Content Plan API Endpoints.

Endpoints:
- POST /api/v1/content-plan/generate
- GET  /api/v1/content-plan/latest
- PATCH /api/v1/content-plan/posts/{post_id}
- POST /api/v1/content-plan/posts/{post_id}/regenerate
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.core.errors import AdVisorException
from backend.app.db.session import get_db
from backend.app.schemas.content_plan import (
    ContentPlanGenerateRequest,
    ContentPlanResponse,
    PostRegenerateRequest,
    PostUpdateRequest,
    ScheduledPostResponse,
)
from backend.app.services.content_director_service import ContentDirectorService
from backend.app.services.llm_client import OpenAICompatibleLLMClient, get_llm_client

router = APIRouter(prefix="/content-plan", tags=["AI Content Director"])


@router.post("/generate", response_model=ContentPlanResponse)
async def generate_content_plan(
    payload: ContentPlanGenerateRequest,
    db: Session = Depends(get_db),
    llm_client: OpenAICompatibleLLMClient = Depends(get_llm_client),
) -> ContentPlanResponse:
    """Generates a 5–7 post weekly 4-part content plan from LightGBM strategy outputs."""
    try:
        return await ContentDirectorService.generate_weekly_plan(
            request=payload,
            db=db,
            llm_client=llm_client,
        )
    except AdVisorException as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/latest", response_model=Optional[ContentPlanResponse])
def get_latest_content_plan(
    db: Session = Depends(get_db),
) -> Optional[ContentPlanResponse]:
    """Returns the latest persisted weekly content plan and its posts (or null if none yet)."""
    return ContentDirectorService.get_latest_plan(db=db)


@router.patch("/posts/{post_id}", response_model=ScheduledPostResponse)
def update_content_plan_post(
    post_id: str,
    payload: PostUpdateRequest,
    db: Session = Depends(get_db),
) -> ScheduledPostResponse:
    """Applies inline edits to a single post's blueprint, schedule slot, platform, or status."""
    try:
        return ContentDirectorService.update_post(post_id=post_id, payload=payload, db=db)
    except AdVisorException as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post("/posts/{post_id}/regenerate", response_model=ScheduledPostResponse)
async def regenerate_content_plan_post(
    post_id: str,
    payload: Optional[PostRegenerateRequest] = None,
    db: Session = Depends(get_db),
    llm_client: OpenAICompatibleLLMClient = Depends(get_llm_client),
) -> ScheduledPostResponse:
    """Calls Groq LLM to regenerate a single post while keeping all sibling posts intact."""
    req = payload or PostRegenerateRequest()
    try:
        return await ContentDirectorService.regenerate_post(
            post_id=post_id,
            payload=req,
            db=db,
            llm_client=llm_client,
        )
    except AdVisorException as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
