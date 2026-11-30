from app.core.exceptions import DomainException


class InvalidActivityEventException(DomainException):
    def __init__(self, message: str = "Invalid study activity event."):
        super().__init__(
            message=message,
            error_code="INVALID_ACTIVITY_EVENT",
            status_code=400,
        )
