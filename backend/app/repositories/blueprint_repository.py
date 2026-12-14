"""AdVisor Backend — Blueprint Persistence Repository.

Reference: docs/04_system_architecture_and_specs.md §3.5.
"""

from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from backend.app.db.models import Blueprint


class BlueprintRepository:
    """Repository handling CRUD operations for generated content blueprints."""

    @classmethod
    def save_blueprint(
        cls,
        db: Session,
        blueprint_id: str,
        strategy_id: str,
        slot_dict: Dict[str, Any],
        topic: str,
        language: str,
        blueprint_dict: Dict[str, Any],
        validation_dict: Dict[str, Any],
        llm_model: str = "gpt-4o-mini",
        prompt_version: str = "v1.0",
    ) -> Blueprint:
        """Persists a generated blueprint entity."""
        record = Blueprint(
            blueprint_id=blueprint_id,
            strategy_id=strategy_id,
            slot_json=slot_dict,
            topic=topic,
            language=language,
            blueprint_json=blueprint_dict,
            validation_json=validation_dict,
            llm_model=llm_model,
            prompt_version=prompt_version,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    @classmethod
    def get_blueprint_by_id(cls, db: Session, blueprint_id: str) -> Optional[Blueprint]:
        """Fetches a blueprint record by its primary key UUID."""
        return db.query(Blueprint).filter(Blueprint.blueprint_id == blueprint_id).first()
