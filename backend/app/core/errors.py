"""AdVisor Backend — Error Types and Uniform Error Envelopes.

Reference: docs/04_system_architecture_and_specs.md §1 (backend/app/core/errors.py).
"""

from typing import Any, Dict, Optional


class AdVisorException(Exception):
    """Base exception for all domain errors."""

    def __init__(
        self,
        message: str,
        code: str = "INTERNAL_ERROR",
        status_code: int = 500,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}


class NotFoundError(AdVisorException):
    """Raised when an entity is not found in the database."""

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(
            message=message,
            code="NOT_FOUND",
            status_code=404,
            details=details,
        )


class ValidationError(AdVisorException):
    """Raised on invalid request inputs or domain invariant violations."""

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(
            message=message,
            code="VALIDATION_ERROR",
            status_code=422,
            details=details,
        )


class InferenceError(AdVisorException):
    """Raised when ML model inference fails."""

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(
            message=message,
            code="INFERENCE_ERROR",
            status_code=500,
            details=details,
        )
