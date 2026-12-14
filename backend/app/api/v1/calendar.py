"""AdVisor Backend — Interactive Content Calendar & Multi-Platform Queue Endpoints.

Endpoints:
- POST /api/v1/calendar/schedule
- GET  /api/v1/calendar/posts
- GET  /api/v1/automation/queue
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.app.core.errors import AdVisorException
from backend.app.db.session import get_db
from backend.app.schemas.content_plan import (
    AutomationQueueResponse,
    CalendarPostsResponse,
    CalendarScheduleRequest,
    CalendarScheduleResponse,
)
from backend.app.services.content_director_service import ContentDirectorService

router = APIRouter(tags=["Content Calendar & Automation Queue"])


@router.post("/calendar/schedule", response_model=CalendarScheduleResponse)
def schedule_calendar_posts(
    payload: CalendarScheduleRequest,
    db: Session = Depends(get_db),
) -> CalendarScheduleResponse:
    """Commits approved or selected Content Plan posts into the Content Calendar."""
    try:
        return ContentDirectorService.schedule_to_calendar(payload=payload, db=db)
    except AdVisorException as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/calendar/posts", response_model=CalendarPostsResponse)
def list_calendar_posts(
    plan_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> CalendarPostsResponse:
    """Lists all posts currently scheduled or queued in the Content Calendar."""
    return ContentDirectorService.get_calendar_posts(db=db, plan_id=plan_id)


@router.get("/automation/queue", response_model=AutomationQueueResponse)
def get_automation_queue(
    plan_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> AutomationQueueResponse:
    """Returns the structured multi-platform publishing queue payload."""
    return ContentDirectorService.get_automation_queue(db=db, plan_id=plan_id)
