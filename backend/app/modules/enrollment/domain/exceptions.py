from app.core.exceptions import DomainException


class EnrollmentNotFoundException(DomainException):
    def __init__(self, message: str = "Class enrollment not found."):
        super().__init__(
            message=message,
            error_code="ENROLLMENT_NOT_FOUND",
            status_code=404,
        )


class DuplicateEnrollmentException(DomainException):
    def __init__(
        self, message: str = "Student is already actively enrolled in this class or another group."
    ):
        super().__init__(
            message=message,
            error_code="DUPLICATE_ENROLLMENT",
            status_code=409,
        )


class CrossTenantEnrollmentException(DomainException):
    def __init__(
        self, message: str = "Student cannot enroll in a classroom outside their organization."
    ):
        super().__init__(
            message=message,
            error_code="CROSS_TENANT_ENROLLMENT_DENIED",
            status_code=403,
        )


class JoinRequestNotFoundException(DomainException):
    def __init__(self, message: str = "Class join request not found or already responded."):
        super().__init__(
            message=message,
            error_code="JOIN_REQUEST_NOT_FOUND",
            status_code=404,
        )
