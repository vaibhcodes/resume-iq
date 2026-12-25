"""Structured domain exceptions for consistent FastAPI error mapping."""


class ResumeIQError(Exception):
    """Base exception for ResumeIQ application errors."""

    status_code: int = 500
    error_code: str = "RESUMEIQ_ERROR"

    def __init__(self, message: str, status_code: int | None = None, error_code: str | None = None):
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        if error_code is not None:
            self.error_code = error_code


class DocumentProcessingError(ResumeIQError):
    status_code = 400
    error_code = "DOCUMENT_PROCESSING_ERROR"


class PermissionDeniedError(ResumeIQError):
    status_code = 403
    error_code = "PERMISSION_DENIED"


class ResourceNotFoundError(ResumeIQError):
    status_code = 404
    error_code = "RESOURCE_NOT_FOUND"


class ValidationGuardError(ResumeIQError):
    status_code = 422
    error_code = "VALIDATION_GUARD_ERROR"
