"""AdVisor Backend — Scheduler API Endpoints.

Implements POST /api/v1/scheduler/plan, GET /api/v1/scheduler/{id}, and GET /api/v1/scheduler/{id}/export.ics.
Reference: docs/04_system_architecture_and_specs.md §3.3.
"""

from typing import Any, Dict
import uuid
from fastapi import APIRouter, Depends, Header, HTTPException, Response, status
from sqlalchemy.orm import Session

from backend.app.core.errors import NotFoundError, ValidationError
from backend.app.db.session import get_db
from backend.app.repositories.schedule_repository import ScheduleRepository
from backend.app.repositories.strategy_repository import StrategyRepository
from backend.app.schemas.scheduler import (
    SchedulePlanRequest,
    SchedulePlanResponse,
)
from backend.app.services.ics_export import IcsExporter
from backend.app.services.scheduler_service import SchedulerService

router = APIRouter(prefix="/scheduler", tags=["Scheduler"])


@router.post(
    "/plan",
    response_model=SchedulePlanResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate deterministic calendar publishing schedule",
)
def plan_schedule(
    request: SchedulePlanRequest,
    db: Session = Depends(get_db),
    x_request_id: str = Header(default=None, alias="X-Request-ID"),
) -> SchedulePlanResponse:
    """Allocates formats via largest-remainder and places slots with min-gap enforcement."""
    req_id = x_request_id or str(uuid.uuid4())
    try:
        response = SchedulerService.generate_plan(
            request=request,
            db=db,
            request_id=req_id,
        )
        return response
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except ValidationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Scheduling plan generation failed: {str(exc)}",
        )


@router.get(
    "/{schedule_id}",
    summary="Retrieve previously generated schedule with slots",
)
def get_schedule(
    schedule_id: str,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Retrieves schedule and all allocated slots by schedule_id."""
    schedule = ScheduleRepository.get_schedule_by_id(db, schedule_id)
    if not schedule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Schedule '{schedule_id}' not found.",
        )

    slots = ScheduleRepository.get_slots_by_schedule_id(db, schedule_id)
    strategy = StrategyRepository.get_strategy_by_id(db, schedule.strategy_id)
    tz_name = strategy.audience_timezone if strategy else "Africa/Cairo"

    return {
        "schedule_id": schedule.schedule_id,
        "strategy_id": schedule.strategy_id,
        "horizon": schedule.horizon,
        "timezone": tz_name,
        "summary": schedule.summary_json,
        "constraints": schedule.constraints_json,
        "created_at": schedule.created_at.isoformat(),
        "slots": [
            {
                "slot_id": s.slot_id,
                "scheduled_at_local": s.scheduled_at_local,
                "scheduled_at_utc": s.scheduled_at_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "day_of_week": s.day_of_week,
                "format": s.format,
                "predicted_score": s.predicted_score,
                "window_rank_source": s.window_rank_source,
                "blueprint_id": s.blueprint_id,
                "status": s.status,
            }
            for s in slots
        ],
    }


@router.get(
    "/{schedule_id}/export.ics",
    summary="Export schedule as RFC-5545 iCalendar file",
)
def export_ics(
    schedule_id: str,
    db: Session = Depends(get_db),
) -> Response:
    """Generates standard .ics calendar file for import into Google Calendar or Apple Calendar."""
    schedule = ScheduleRepository.get_schedule_by_id(db, schedule_id)
    if not schedule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Schedule '{schedule_id}' not found.",
        )

    slots = ScheduleRepository.get_slots_by_schedule_id(db, schedule_id)
    strategy = StrategyRepository.get_strategy_by_id(db, schedule.strategy_id)
    platform = strategy.platform if strategy else "social_media"
    tz_name = strategy.audience_timezone if strategy else "Africa/Cairo"

    slots_payload = [
        {
            "slot_id": s.slot_id,
            "format": s.format,
            "predicted_score": s.predicted_score,
            "scheduled_at_local": s.scheduled_at_local,
            "scheduled_at_utc": s.scheduled_at_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "blueprint_id": s.blueprint_id,
        }
        for s in slots
    ]

    ics_content = IcsExporter.export(
        schedule_id=schedule_id,
        platform=platform,
        timezone_name=tz_name,
        slots=slots_payload,
    )

    return Response(
        content=ics_content,
        media_type="text/calendar",
        headers={
            "Content-Disposition": f"attachment; filename=schedule_{schedule_id}.ics",
            "Cache-Control": "no-cache",
        },
    )
