from app.core.exceptions import DomainException


class ProfileNotFoundException(DomainException):
    def __init__(self, message: str = "Profile not found."):
        super().__init__(
            message=message,
            error_code="PROFILE_NOT_FOUND",
            status_code=404,
        )


class UnauthorizedProfileAccessException(DomainException):
    def __init__(self, message: str = "You are not authorized to view or modify this profile."):
        super().__init__(
            message=message,
            error_code="PROFILE_ACCESS_DENIED",
            status_code=403,
        )
