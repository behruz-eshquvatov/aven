from app.core.exceptions import DomainException


class OrganizationNotFoundException(DomainException):
    def __init__(self, message: str = "Organization not found."):
        super().__init__(
            message=message,
            error_code="ORGANIZATION_NOT_FOUND",
            status_code=404,
        )


class OrganizationAlreadyExistsException(DomainException):
    def __init__(self, message: str = "Organization name already exists."):
        super().__init__(
            message=message,
            error_code="ORGANIZATION_ALREADY_EXISTS",
            status_code=409,
        )


class OrganizationInactiveException(DomainException):
    def __init__(self, message: str = "Organization is inactive or suspended."):
        super().__init__(
            message=message,
            error_code="ORGANIZATION_INACTIVE",
            status_code=403,
        )


class MembershipNotFoundException(DomainException):
    def __init__(self, message: str = "Organization membership not found."):
        super().__init__(
            message=message,
            error_code="MEMBERSHIP_NOT_FOUND",
            status_code=404,
        )


class DuplicateMembershipException(DomainException):
    def __init__(self, message: str = "User is already a member of this organization."):
        super().__init__(
            message=message,
            error_code="DUPLICATE_MEMBERSHIP",
            status_code=409,
        )


class InvalidMembershipRoleException(DomainException):
    def __init__(self, message: str = "Invalid organization membership role."):
        super().__init__(
            message=message,
            error_code="INVALID_MEMBERSHIP_ROLE",
            status_code=400,
        )


class InvitationNotFoundException(DomainException):
    def __init__(self, message: str = "Organization invitation not found."):
        super().__init__(
            message=message,
            error_code="INVITATION_NOT_FOUND",
            status_code=404,
        )


class InvitationExpiredException(DomainException):
    def __init__(self, message: str = "Organization invitation has expired."):
        super().__init__(
            message=message,
            error_code="INVITATION_EXPIRED",
            status_code=400,
        )


class InvitationAlreadyAcceptedException(DomainException):
    def __init__(self, message: str = "Organization invitation has already been accepted."):
        super().__init__(
            message=message,
            error_code="INVITATION_ALREADY_ACCEPTED",
            status_code=400,
        )
