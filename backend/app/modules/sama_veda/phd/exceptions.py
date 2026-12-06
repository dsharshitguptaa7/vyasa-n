"""Domain exception hierarchy for SAMIKSHA Ph.D. Process Management."""
from typing import Any, Optional


class PhdDomainError(Exception):
    """Base domain exception mapped cleanly to standard VYASA ApiResponse JSON errors."""

    status_code: int = 400
    code: str = "PHD_DOMAIN_ERROR"

    def __init__(
        self,
        message: str,
        *,
        code: Optional[str] = None,
        status_code: Optional[int] = None,
        details: Optional[Any] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code
        self.details = details


class PhdNotFoundError(PhdDomainError):
    status_code = 404
    code = "PHD_NOT_FOUND"


class PhdPermissionError(PhdDomainError):
    status_code = 403
    code = "PHD_FORBIDDEN"


class PhdConflictError(PhdDomainError):
    status_code = 409
    code = "PHD_CONFLICT"


class PhdValidationError(PhdDomainError):
    status_code = 422
    code = "PHD_VALIDATION_ERROR"


class PhdRoutingError(PhdDomainError):
    status_code = 422
    code = "PHD_ROUTING_ERROR"


class PhdStageGuardError(PhdDomainError):
    status_code = 409
    code = "PHD_STAGE_GUARD_VIOLATION"


class PhdStorageValidationError(PhdDomainError):
    status_code = 400
    code = "PHD_STORAGE_ERROR"
