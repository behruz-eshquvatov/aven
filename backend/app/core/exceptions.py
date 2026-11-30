from typing import Any


class DomainException(Exception):
    """Base class for all application domain exceptions."""

    def __init__(
        self,
        message: str,
        error_code: str = "DOMAIN_ERROR",
        status_code: int = 400,
        details: dict[str, Any] | None = None,
    ):
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.status_code = status_code
        self.details = details or {}


class EntityNotFoundException(DomainException):
    def __init__(self, entity_name: str, identifier: str):
        super().__init__(
            message=f"{entity_name} with identifier '{identifier}' was not found.",
            error_code="RESOURCE_NOT_FOUND",
            status_code=404,
            details={"entity": entity_name, "identifier": identifier},
        )


class AuthenticationException(DomainException):
    def __init__(self, message: str = "Invalid or expired authentication credentials."):
        super().__init__(
            message=message,
            error_code="AUTHENTICATION_FAILED",
            status_code=401,
        )


class PermissionDeniedException(DomainException):
    def __init__(self, message: str = "You do not have permission to access this resource."):
        super().__init__(
            message=message,
            error_code="PERMISSION_DENIED",
            status_code=403,
        )


class TenantViolationException(DomainException):
    def __init__(self, message: str = "Access denied across tenant boundary."):
        super().__init__(
            message=message,
            error_code="TENANT_ACCESS_DENIED",
            status_code=403,
        )


class ExamStateException(DomainException):
    def __init__(self, message: str, error_code: str = "EXAM_STATE_ERROR"):
        super().__init__(
            message=message,
            error_code=error_code,
            status_code=409,
        )


class ConcurrentModificationException(DomainException):
    def __init__(self, message: str = "Resource was updated concurrently. Please retry."):
        super().__init__(
            message=message,
            error_code="CONCURRENT_MODIFICATION",
            status_code=409,
        )


class ValidationException(DomainException):
    def __init__(self, message: str, details: dict[str, Any] | None = None):
        super().__init__(
            message=message,
            error_code="VALIDATION_FAILED",
            status_code=400,
            details=details,
        )
