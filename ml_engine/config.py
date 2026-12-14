"""AdVisor ML Engine — Configuration Settings.

Encapsulates typed settings, paths, seeds, K-bagging count, smoothing parameters,
and format mix floors. Uses Pydantic Settings with robust fallback support.
"""

from pathlib import Path
from typing import Any

try:
    from pydantic_settings import BaseSettings, SettingsConfigDict
    from pydantic import Field
    HAS_PYDANTIC_SETTINGS = True
except ImportError:
    try:
        from pydantic import BaseModel, Field  # type: ignore
        BaseSettings = BaseModel  # type: ignore
        SettingsConfigDict = dict  # type: ignore
        HAS_PYDANTIC_SETTINGS = False
    except ImportError:
        HAS_PYDANTIC_SETTINGS = False
        BaseSettings = object  # type: ignore
        def Field(default: Any = None, **kwargs: Any) -> Any:  # type: ignore
            return default
        SettingsConfigDict = dict  # type: ignore


class MLEngineSettings(BaseSettings):
    """
    [WHAT IT DOES]: Centralizes all hyperparameters, directory paths, random seeds, and pipeline settings.
    [CASE STUDY / EXAMPLE]: K_BAGGING=10 trains 10 models per goal; MIN_FORMAT_SHARE_FLOOR=0.10 guarantees >=10% per format.
    [DEFENSE POINT]: Eliminates magic numbers from code, ensuring single-point auditability and reproducibility.
    [SPEAKER CUE (بالعربي)]: الكلاس ده مجمع كل إعدادات الـ ML والـ Paths والـ Hyperparameters في مكان واحد عشان مفيش رقم سحري يكون تايه في الكود.
    """

    # Core Paths
    PROJECT_ROOT: Path = Field(
        default_factory=lambda: Path(__file__).resolve().parent.parent,
        description="Root directory of the AdVisor repository",
    )
    DATA_DIR: Path = Field(
        default_factory=lambda: Path(__file__).resolve().parent.parent / "data",
        description="Path to data directory containing raw, processed, schemas, seeds",
    )
    RAW_DATA_DIR: Path = Field(
        default_factory=lambda: Path(__file__).resolve().parent.parent / "data" / "raw",
        description="Path to raw datasets for Tier A, Tier B, Tier C",
    )
    PROCESSED_DATA_DIR: Path = Field(
        default_factory=lambda: Path(__file__).resolve().parent.parent / "data" / "processed",
        description="Path to processed parquet datasets",
    )
    ARTIFACT_DIR: Path = Field(
        default_factory=lambda: Path(__file__).resolve().parent / "artifacts",
        description="Path to model artifact registry",
    )

    # Determinism & Reproducibility
    RANDOM_SEED: int = Field(default=42, description="Global random seed")

    # Cross-Validation & Bagging Parameters
    K_BAGGING: int = Field(default=10, description="Number of bagged models per objective")
    CV_FOLDS: int = Field(default=5, description="Number of GroupKFold splits by account_id")

    # Smoothed Out-of-Fold Target Encoding (m in [10, 20])
    M_SMOOTHING: float = Field(default=20.0, description="Smoothing parameter m for OOF TE")

    # Quantile Head Probabilities
    QUANTILE_ALPHA_LOW: float = Field(default=0.10, description="Lower quantile head (P10)")
    QUANTILE_ALPHA_HIGH: float = Field(default=0.90, description="Upper quantile head (P90)")

    # Format Mix Optimization
    MIN_FORMAT_SHARE_FLOOR: float = Field(
        default=0.10,
        description="Mandatory minimum format share floor (p_f >= 0.10)",
    )
    SOFTMAX_TEMPERATURE: float = Field(
        default=1.0,
        description="Temperature T for format mix softmax scaling",
    )

    # Timezone & Regional Defaults
    DEFAULT_TIMEZONE: str = Field(
        default="Africa/Cairo",
        description="Default audience timezone for local clock cyclical features",
    )
    COLD_START_FOLLOWERS: int = Field(
        default=10000,
        description="Default follower count for cold start accounts",
    )

    if HAS_PYDANTIC_SETTINGS:
        model_config = SettingsConfigDict(
            env_prefix="ADVISOR_ML_",
            env_file=".env",
            env_file_encoding="utf-8",
            extra="ignore",
        )
    else:
        def __init__(self, **kwargs: Any):
            super().__init__()
            for k, v in kwargs.items():
                setattr(self, k, v)


# Global singleton settings instance
settings = MLEngineSettings()
