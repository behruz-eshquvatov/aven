from app.core.exceptions import DomainException


class AssignmentNotFoundException(DomainException):
    def __init__(self, message: str = "Assignment not found."):
        super().__init__(
            message=message,
            error_code="ASSIGNMENT_NOT_FOUND",
            status_code=404,
        )


class UnauthorizedAssignmentAccessException(DomainException):
    def __init__(
        self, message: str = "You do not have permission to view or manage this assignment."
    ):
        super().__init__(
            message=message,
            error_code="ASSIGNMENT_ACCESS_DENIED",
            status_code=403,
        )
