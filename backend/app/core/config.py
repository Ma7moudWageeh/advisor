"""AdVisor Backend: Core Configuration & Environment Settings.

Enforces:
- Typed settings using pydantic-settings.
- Default database URL (SQLite for local MVP, Postgres compatible via SQLAlchemy).
- Canonical defaults matching docs/04_system_architecture_and_specs.md.
"""

import json
from typing import Annotated, Any, List, Optional
from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Application runtime settings loaded from environment or .env file."""

    model_config = SettingsConfigDict(
        env_file=(".env", "backend/.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    PROJECT_NAME: str = "AdVisor API"
    VERSION: str = "1.0.0"
    API_PREFIX: str = "/api/v1"
    ENVIRONMENT: str = "development"

    # Database
    DATABASE_URL: str = "sqlite:///./advisor.db"

    # Localization
    DEFAULT_TIMEZONE: str = "Africa/Cairo"

    # Security & CORS
    API_KEY: Optional[str] = None
    CORS_ORIGINS: Annotated[List[str], NoDecode] = ["*"]

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: Any) -> List[str]:
        if isinstance(value, list):
            return [str(v).strip() for v in value if str(v).strip()]
        if isinstance(value, str):
            raw = value.strip()
            if not raw:
                return ["*"]
            if raw.startswith("["):
                parsed = json.loads(raw)
                return [str(v).strip() for v in parsed if str(v).strip()]
            return [item.strip() for item in raw.split(",") if item.strip()]
        return ["*"]

    # ML Artifacts
    ARTIFACT_DIR: str = "ml_engine/artifacts"

    # External OpenAI-Compatible LLM Gateway (e.g., OmniRoute / Groq / Gemini Proxy)
    LLM_ENABLED: bool = False
    LLM_BASE_URL: str = "http://localhost:20128/v1"
    LLM_API_KEY: str = ""
    LLM_MODEL: str = "auto"
    LLM_TIMEOUT_SECONDS: float = 60.0
    LLM_MAX_TOKENS: int = 5000
    LLM_REASONING_EFFORT: Optional[str] = "low"


settings = Settings()
