"""AdVisor Backend — Feedback & Residual Persistence Repository.

Reference: docs/04_system_architecture_and_specs.md §3.4, §3.5.
Guarantees idempotency and closed-loop residual logging (P6).
"""

from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from backend.app.db.models import Actual, Residual


class FeedbackRepository:
    """Repository handling CRUD operations for actuals feedback and residuals."""

    @classmethod
    def get_actual_by_idempotency_key(
        cls,
        db: Session,
        idempotency_key: str,
    ) -> Optional[Actual]:
        """Finds existing actuals record by unique idempotency key."""
        return db.query(Actual).filter(Actual.idempotency_key == idempotency_key).first()

    @classmethod
    def save_actual_and_residuals(
        cls,
        db: Session,
        feedback_id: str,
        strategy_id: str,
        slot_id: str,
        observed_at: datetime,
        maturity_hours: int,
        actuals_dict: Dict[str, Any],
        actuals_source: str,
        idempotency_key: str,
        residual_dict: Dict[str, Any],
        response_cache: Dict[str, Any],
    ) -> Tuple[Actual, Residual]:
        """Persists actual and associated residual in an atomic transaction."""
        actual = Actual(
            feedback_id=feedback_id,
            strategy_id=strategy_id,
            slot_id=slot_id,
            observed_at=observed_at,
            maturity_hours=maturity_hours,
            actuals_json=actuals_dict,
            actuals_source=actuals_source,
            idempotency_key=idempotency_key,
            response_json=response_cache,
        )
        db.add(actual)

        residual = Residual(
            feedback_id=feedback_id,
            objective=residual_dict["objective"],
            actual_normalized=float(residual_dict["actual_normalized"]),
            predicted_normalized=float(residual_dict["predicted_normalized"]),
            residual=float(residual_dict["residual"]),
            within_p10_p90=bool(residual_dict["within_p10_p90"]),
        )
        db.add(residual)

        db.commit()
        db.refresh(actual)
        db.refresh(residual)
        return actual, residual

    @classmethod
    def get_residuals_by_strategy_id(
        cls,
        db: Session,
        strategy_id: str,
    ) -> List[Residual]:
        """Retrieves all residuals associated with a strategy across all its feedback logs."""
        return (
            db.query(Residual)
            .join(Actual, Actual.feedback_id == Residual.feedback_id)
            .filter(Actual.strategy_id == strategy_id)
            .all()
        )
