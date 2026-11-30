from app.core.exceptions import DomainException


class ClassroomNotFoundException(DomainException):
    def __init__(self, message: str = "Classroom not found."):
        super().__init__(
            message=message,
            error_code="CLASSROOM_NOT_FOUND",
            status_code=404,
        )


class UnauthorizedClassroomAccessException(DomainException):
    def __init__(
        self, message: str = "You do not have permission to access or modify this classroom."
    ):
        super().__init__(
            message=message,
            error_code="CLASSROOM_ACCESS_DENIED",
            status_code=403,
        )


class ClassroomArchivedException(DomainException):
    def __init__(self, message: str = "Classroom is archived and cannot be modified."):
        super().__init__(
            message=message,
            error_code="CLASSROOM_ARCHIVED",
            status_code=400,
        )
