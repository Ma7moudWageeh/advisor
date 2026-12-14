"""AdVisor Backend — Strategy Persistence Repository.

Implements database transactions for persisting full 504-candidate grids and strategy recommendations.
Enforces P6: Closed-loop logging of predictions.
"""

from typing import Any, Dict, List, Optional
import pandas as pd
from sqlalchemy.orm import Session

from backend.app.db.models import Prediction, Strategy, StrategyPayload


class StrategyRepository:
    """Repository handling database access for strategies and prediction grids."""

    @classmethod
    def save_strategy_and_grid(
        cls,
        db: Session,
        strategy_dict: Dict[str, Any],
        scored_grid_df: pd.DataFrame,
        payload_dict: Dict[str, Any],
    ) -> Strategy:
        """Persists strategy entity, full 504 prediction rows, and metadata payload atomically."""
        strategy_id = str(strategy_dict["strategy_id"])

        strategy = Strategy(
            strategy_id=strategy_id,
            platform=strategy_dict["platform"],
            business_niche=strategy_dict["business_niche"],
            campaign_goal=strategy_dict["campaign_goal"],
            follower_count_used=strategy_dict["follower_count_used"],
            audience_timezone=strategy_dict["audience_timezone"],
            model_version=strategy_dict["model_version"],
            feature_schema_hash=strategy_dict["feature_schema_hash"],
        )
        db.add(strategy)

        # Build full 504 prediction objects for bulk insertion
        prediction_objs: List[Prediction] = []
        for _, row in scored_grid_df.iterrows():
            pred = Prediction(
                strategy_id=strategy_id,
                rank=int(row["rank"]) if pd.notna(row.get("rank")) else None,
                day_of_week=int(row["day_of_week"]),
                hour_local=int(row["hour_local"]),
                format=str(row["format_type"]),
                predicted_score=float(row["predicted_score"]),
                score_p10=float(row["score_p10"]),
                score_p90=float(row["score_p90"]),
                confidence_score=float(row.get("confidence_score", 0.0)),
            )
            prediction_objs.append(pred)

        db.bulk_save_objects(prediction_objs)

        # Save metadata payload
        payload = StrategyPayload(
            strategy_id=strategy_id,
            format_split_json=payload_dict.get("format_split", {}),
            family_importance_json=payload_dict.get("feature_family_importance", {}),
            hook_rules_json=payload_dict.get("hook_rules", []),
            provenance_json=payload_dict.get("data_provenance", {}),
        )
        db.add(payload)

        db.commit()
        db.refresh(strategy)
        return strategy

    @classmethod
    def get_strategy_by_id(cls, db: Session, strategy_id: str) -> Optional[Strategy]:
        """Fetches a strategy by its unique UUID."""
        return db.query(Strategy).filter(Strategy.strategy_id == strategy_id).first()

    @classmethod
    def get_predictions_by_strategy_id(cls, db: Session, strategy_id: str) -> List[Prediction]:
        """Fetches all prediction rows for a given strategy."""
        return db.query(Prediction).filter(Prediction.strategy_id == strategy_id).all()
