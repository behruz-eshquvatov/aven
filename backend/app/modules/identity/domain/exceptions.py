from app.core.exceptions import DomainException


class UserAlreadyExistsException(DomainException):
    def __init__(self, email: str):
        super().__init__(
            message="This email is already registered.",
            error_code="EMAIL_ALREADY_EXISTS",
            status_code=409,
            details={"email": email},
        )


class InvalidCredentialsException(DomainException):
    def __init__(self, message: str = "Invalid email or password."):
        super().__init__(
            message=message,
            error_code="INVALID_CREDENTIALS",
            status_code=401,
        )


class AccountSuspendedException(DomainException):
    def __init__(self, message: str = "This account has been deactivated or suspended."):
        super().__init__(
            message=message,
            error_code="ACCOUNT_SUSPENDED",
            status_code=403,
        )


class InvalidOtpException(DomainException):
    def __init__(
        self, message: str = "The verification code is invalid, expired, or already used."
    ):
        super().__init__(
            message=message,
            error_code="INVALID_OTP",
            status_code=400,
        )


class TokenReuseDetectedException(DomainException):
    def __init__(
        self,
        message: str = "Security alert: token reuse detected. All sessions in this chain have been revoked.",
    ):
        super().__init__(
            message=message,
            error_code="TOKEN_REUSE_DETECTED",
            status_code=401,
        )


class InvalidTokenException(DomainException):
    def __init__(self, message: str = "Token is invalid or expired."):
        super().__init__(
            message=message,
            error_code="INVALID_TOKEN",
            status_code=401,
        )
