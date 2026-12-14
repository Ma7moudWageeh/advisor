"""AdVisor Backend — Schedule Persistence Repository.

Reference: docs/04_system_architecture_and_specs.md §3.5.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from backend.app.db.models import Schedule, ScheduleSlot


class ScheduleRepository:
    """Repository handling CRUD operations for calendars and scheduled publication slots."""

    @classmethod
    def save_schedule_and_slots(
        cls,
        db: Session,
        schedule_id: str,
        strategy_id: str,
        horizon: str,
        start_date: datetime,
        constraints_dict: Dict[str, Any],
        summary_dict: Dict[str, Any],
        slots_data: List[Dict[str, Any]],
    ) -> Schedule:
        """Persists schedule record and associated slots in an atomic transaction."""
        schedule = Schedule(
            schedule_id=schedule_id,
            strategy_id=strategy_id,
            horizon=horizon,
            start_date=start_date,
            constraints_json=constraints_dict,
            summary_json=summary_dict,
        )
        db.add(schedule)

        slot_records: List[ScheduleSlot] = []
        for s in slots_data:
            # Parse scheduled_at_utc string to datetime if needed
            dt_utc_str = s["scheduled_at_utc"].replace("Z", "+00:00")
            dt_utc = datetime.fromisoformat(dt_utc_str)

            slot_rec = ScheduleSlot(
                slot_id=s["slot_id"],
                schedule_id=schedule_id,
                scheduled_at_utc=dt_utc,
                scheduled_at_local=s.get("scheduled_at_local"),
                day_of_week=s.get("day_of_week"),
                format=s["format"],
                predicted_score=float(s["predicted_score"]),
                window_rank_source=s.get("window_rank_source"),
                blueprint_id=s.get("blueprint_id"),
                status=s.get("status", "planned"),
            )
            slot_records.append(slot_rec)

        db.bulk_save_objects(slot_records)
        db.commit()
        db.refresh(schedule)
        return schedule

    @classmethod
    def get_schedule_by_id(cls, db: Session, schedule_id: str) -> Optional[Schedule]:
        """Fetches a schedule record by its UUID."""
        return db.query(Schedule).filter(Schedule.schedule_id == schedule_id).first()

    @classmethod
    def get_slots_by_schedule_id(cls, db: Session, schedule_id: str) -> List[ScheduleSlot]:
        """Fetches all slots for a given schedule ordered by publication time."""
        return (
            db.query(ScheduleSlot)
            .filter(ScheduleSlot.schedule_id == schedule_id)
            .order_by(ScheduleSlot.scheduled_at_utc.asc())
            .all()
        )
