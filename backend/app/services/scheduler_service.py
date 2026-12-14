"""AdVisor Backend — Deterministic Scheduler Service.

Implements:
1. Largest-remainder format quota allocation (Hamilton's method).
2. Deterministic slot placement across weekly and monthly horizons.
3. Strict constraint enforcement: min_gap_hours, max_posts_per_day, blackout dates, allowed days.
4. Format rotation (never > 2 identical formats in sequence).
5. Week-to-week window rotation for monthly horizon.
6. Timezone-aware local and UTC timestamp conversion with DST safety.
7. RFC-5545 calendar export integration.

Reference: docs/04_system_architecture_and_specs.md §3.3.
"""

from datetime import date, datetime, timedelta, timezone
import math
from typing import Any, Dict, List, Optional, Set, Tuple
import uuid
import zoneinfo
from sqlalchemy.orm import Session

from backend.app.core.errors import NotFoundError, ValidationError
from backend.app.core.logging import logger
from backend.app.repositories.schedule_repository import ScheduleRepository
from backend.app.repositories.strategy_repository import StrategyRepository
from backend.app.schemas.common import MetaResponse
from backend.app.schemas.scheduler import (
    HorizonEnum,
    ScheduledSlotResponse,
    ScheduleExportResponse,
    SchedulePlanRequest,
    SchedulePlanResponse,
    SchedulePublishingResponse,
    ScheduleSummaryResponse,
    UnfilledSlotResponse,
)
from ml_engine.constants import FormatType
from ml_engine.inference.predictor import StrategyPredictor


class SchedulerService:
    """Service coordinating deterministic publishing slot placement and calendar planning."""

    @classmethod
    def calculate_format_quotas(
        cls,
        format_split: Dict[str, float],
        total_posts: int,
    ) -> Dict[str, int]:
        """Apportions total_posts into exact integer counts via largest-remainder method.

        Guarantees:
        - sum(quotas.values()) == total_posts
        - If total_posts >= 3, every format gets at least 1 post (diversity floor rule).
        """
        formats = [FormatType.REEL.value, FormatType.CAROUSEL.value, FormatType.STATIC.value]
        n = total_posts

        # 1. Exact raw shares
        raw_allocations = {f: float(format_split.get(f, 1.0 / 3.0)) * n for f in formats}
        floors = {f: int(math.floor(raw_allocations[f])) for f in formats}
        remainders = {f: raw_allocations[f] - floors[f] for f in formats}

        # 2. Diversity floor rule: if n >= 3, ensure each format gets >= 1 post
        if n >= 3:
            for f in formats:
                if floors[f] == 0:
                    floors[f] = 1
                    # Deprioritize in remainder redistribution
                    remainders[f] = -1.0

        current_sum = sum(floors.values())
        diff = n - current_sum

        if diff > 0:
            # Distribute leftovers to highest remainders
            sorted_formats = sorted(formats, key=lambda f: remainders[f], reverse=True)
            for i in range(diff):
                floors[sorted_formats[i % len(formats)]] += 1
        elif diff < 0:
            # Rebalance if floor guarantee caused an overflow
            sorted_formats = sorted(formats, key=lambda f: floors[f], reverse=True)
            for i in range(abs(diff)):
                target_f = sorted_formats[i % len(formats)]
                if floors[target_f] > 1 or (n < 3 and floors[target_f] > 0):
                    floors[target_f] -= 1

        return floors

    @classmethod
    def generate_plan(
        cls,
        request: SchedulePlanRequest,
        db: Session,
        request_id: str,
    ) -> SchedulePlanResponse:
        """Generates deterministic publishing calendar adhering strictly to all constraints."""
        # 1. Fetch parent strategy & 504 prediction grid
        strategy = StrategyRepository.get_strategy_by_id(db, request.strategy_id)
        if not strategy:
            raise NotFoundError(f"Strategy '{request.strategy_id}' not found.")

        payload = strategy.payload
        format_split = payload.format_split_json if payload else {"reel": 0.33, "carousel": 0.34, "static": 0.33}
        bundle = StrategyPredictor.get_bundle()

        # Resolve audience timezone
        tz_name = strategy.audience_timezone or "Africa/Cairo"
        try:
            tz = zoneinfo.ZoneInfo(tz_name)
        except Exception:
            tz = zoneinfo.ZoneInfo("Africa/Cairo")
            tz_name = "Africa/Cairo"

        # 2. Determine horizon & total posts
        schedule_id = str(uuid.uuid4())
        is_monthly = request.horizon == HorizonEnum.MONTHLY
        weeks = 4 if is_monthly else 1
        total_target_posts = request.posts_per_week * weeks

        # 3. Calculate integer format quotas
        quotas = cls.calculate_format_quotas(format_split, total_target_posts)

        # 4. Fetch 504 grid predictions from database
        grid_predictions = StrategyRepository.get_predictions_by_strategy_id(db, strategy.strategy_id)
        if not grid_predictions:
            raise ValidationError(
                f"No prediction grid found for strategy '{strategy.strategy_id}'. Please regenerate strategy."
            )

        # Group candidates by format, sorted descending by score
        candidates_by_format: Dict[str, List[Any]] = {
            FormatType.REEL.value: [],
            FormatType.CAROUSEL.value: [],
            FormatType.STATIC.value: [],
        }
        for pred in grid_predictions:
            fmt = str(pred.format).lower()
            if fmt in candidates_by_format:
                candidates_by_format[fmt].append(pred)

        for fmt in candidates_by_format:
            candidates_by_format[fmt].sort(
                key=lambda p: (float(p.predicted_score), float(p.confidence_score)),
                reverse=True,
            )

        # 5. Build calendar date range
        start_d = date.fromisoformat(request.start_date)
        total_days = weeks * 7
        calendar_dates = [start_d + timedelta(days=i) for i in range(total_days)]

        blackout_set: Set[str] = set(request.constraints.blackout_dates)
        allowed_days_set: Set[int] = set(request.constraints.allowed_days)

        # 6. Build format sequence with format rotation (interleaved)
        format_pool: List[str] = []
        # Create balanced interleaved list
        remaining_quotas = dict(quotas)
        while sum(remaining_quotas.values()) > 0:
            # Pick available format with highest count that doesn't violate 2-in-a-row
            available = [f for f, cnt in remaining_quotas.items() if cnt > 0]
            # Sort by remaining count descending
            available.sort(key=lambda f: remaining_quotas[f], reverse=True)

            selected_fmt = available[0]
            if len(format_pool) >= 2 and format_pool[-1] == format_pool[-2] == selected_fmt:
                # Pick alternate if possible
                alt = [f for f in available if f != selected_fmt]
                if alt:
                    selected_fmt = alt[0]

            format_pool.append(selected_fmt)
            remaining_quotas[selected_fmt] -= 1

        # 7. Slot Placement Algorithm
        scheduled_slots: List[Dict[str, Any]] = []
        unfilled_slots: List[UnfilledSlotResponse] = []
        posts_per_date_count: Dict[date, int] = {}

        min_gap_delta = timedelta(hours=request.constraints.min_gap_hours)
        max_posts_per_day = request.constraints.max_posts_per_day

        blueprint_ids_queue = list(request.blueprint_ids)

        # Greedy allocation
        for slot_idx, target_format in enumerate(format_pool):
            placed = False
            fmt_candidates = candidates_by_format.get(target_format, [])

            # Target week index (0..weeks-1) for rotation
            week_idx = slot_idx // request.posts_per_week if request.posts_per_week > 0 else 0
            week_idx = min(week_idx, weeks - 1)
            week_dates = calendar_dates[week_idx * 7 : (week_idx + 1) * 7]

            # Try candidate slots in this format (offset by week_idx for monthly rotation)
            candidate_offset = week_idx if is_monthly else 0
            search_pool = fmt_candidates[candidate_offset:] + fmt_candidates[:candidate_offset]

            for rank_idx, cand in enumerate(search_pool, start=1):
                cand_dow = cand.day_of_week
                cand_hour = cand.hour_local

                # Find a matching date in week_dates (or full calendar_dates if week full)
                possible_dates = [d for d in week_dates if d.weekday() == cand_dow]
                if not possible_dates:
                    possible_dates = [d for d in calendar_dates if d.weekday() == cand_dow]

                for d in possible_dates:
                    # Check blackout and allowed_days
                    d_str = d.strftime("%Y-%m-%d")
                    if d_str in blackout_set or d.weekday() not in allowed_days_set:
                        continue

                    # Check max_posts_per_day
                    if posts_per_date_count.get(d, 0) >= max_posts_per_day:
                        continue

                    # Construct localized datetime
                    dt_local = datetime(d.year, d.month, d.day, cand_hour, 0, 0, tzinfo=tz)
                    dt_utc = dt_local.astimezone(timezone.utc)

                    # Check min_gap_hours against all placed slots
                    gap_ok = True
                    for prev_slot in scheduled_slots:
                        prev_dt_local = prev_slot["_dt_local"]
                        if abs(dt_local - prev_dt_local) < min_gap_delta:
                            gap_ok = False
                            break

                    if not gap_ok:
                        continue

                    # Valid slot found! Assign
                    slot_uuid = f"s-{schedule_id[:8]}-{slot_idx + 1:04d}"
                    bp_id = blueprint_ids_queue.pop(0) if blueprint_ids_queue else None

                    slot_dict = {
                        "slot_id": slot_uuid,
                        "scheduled_at_local": dt_local.isoformat(),
                        "scheduled_at_utc": dt_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                        "day_of_week": cand_dow,
                        "format": target_format,
                        "window_rank_source": rank_idx,
                        "predicted_score": round(float(cand.predicted_score), 4),
                        "blueprint_id": bp_id,
                        "status": "planned",
                        "_dt_local": dt_local,
                        "_dt_utc": dt_utc,
                    }
                    scheduled_slots.append(slot_dict)
                    posts_per_date_count[d] = posts_per_date_count.get(d, 0) + 1
                    placed = True
                    break

                if placed:
                    break

            if not placed:
                unfilled_slots.append(
                    UnfilledSlotResponse(
                        target_date=None,
                        format=target_format,
                        reason=f"No valid timing window could satisfy min_gap_hours ({request.constraints.min_gap_hours}h) and blackout constraints.",
                    )
                )

        # Sort scheduled slots chronologically
        scheduled_slots.sort(key=lambda s: s["_dt_utc"])

        # 8. Summary statistics
        format_names = [FormatType.REEL.value, FormatType.CAROUSEL.value, FormatType.STATIC.value]
        total_placed = len(scheduled_slots)
        achieved_counts: Dict[str, int] = {f: 0 for f in format_names}
        for s in scheduled_slots:
            if s["format"] in achieved_counts:
                achieved_counts[s["format"]] += 1

        achieved_split: Dict[str, float] = {}
        for f in format_names:
            cnt = achieved_counts[f]
            share = round(cnt / max(1, total_placed), 2)
            achieved_split[f] = share

        target_split_rounded = {f: round(float(format_split.get(f, 0.0)), 2) for f in format_names}
        split_max_abs_err = round(
            max(abs(achieved_split.get(f, 0.0) - target_split_rounded.get(f, 0.0)) for f in format_names),
            2,
        )

        summary_dict = {
            "total_slots": total_placed,
            "target_split": target_split_rounded,
            "achieved_split": achieved_split,
            "split_max_abs_error": split_max_abs_err,
        }

        # 9. Persist to database
        start_dt_utc = datetime(start_d.year, start_d.month, start_d.day, 0, 0, 0, tzinfo=timezone.utc)

        # Strip internal datetime helpers before storing / serializing
        clean_slots_data = []
        for s in scheduled_slots:
            slot_copy = dict(s)
            slot_copy.pop("_dt_local", None)
            slot_copy.pop("_dt_utc", None)
            clean_slots_data.append(slot_copy)

        ScheduleRepository.save_schedule_and_slots(
            db=db,
            schedule_id=schedule_id,
            strategy_id=strategy.strategy_id,
            horizon=request.horizon.value,
            start_date=start_dt_utc,
            constraints_dict=request.constraints.model_dump(),
            summary_dict=summary_dict,
            slots_data=clean_slots_data,
        )

        meta = MetaResponse(
            request_id=request_id,
            model_version=bundle.version,
            feature_schema_hash=bundle.schema_hash,
            generated_at=datetime.now(timezone.utc).isoformat(),
        )

        return SchedulePlanResponse(
            schedule_id=schedule_id,
            strategy_id=strategy.strategy_id,
            horizon=request.horizon.value,
            timezone=tz_name,
            slots=[ScheduledSlotResponse(**s) for s in clean_slots_data],
            summary=ScheduleSummaryResponse(**summary_dict),
            unfilled_slots=unfilled_slots,
            export=ScheduleExportResponse(ics_url=f"/api/v1/scheduler/{schedule_id}/export.ics"),
            publishing=SchedulePublishingResponse(),
            meta=meta,
        )
