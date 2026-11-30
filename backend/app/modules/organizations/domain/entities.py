from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any


class OrganizationStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"


class MembershipRole(StrEnum):
    ORGANIZATION_ADMIN = "organization_admin"
    TEACHER = "teacher"
    STUDENT = "student"


class MembershipStatus(StrEnum):
    ACTIVE = "active"
    INVITED = "invited"
    SUSPENDED = "suspended"
    LEFT = "left"


class InvitationStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    EXPIRED = "expired"
    REVOKED = "revoked"


@dataclass
class Organization:
    id: str
    name: str
    normalized_name: str
    status: str = OrganizationStatus.ACTIVE.value
    settings: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def is_active(self) -> bool:
        return self.status == OrganizationStatus.ACTIVE.value

    def deactivate(self) -> None:
        self.status = OrganizationStatus.INACTIVE.value
        self.updated_at = datetime.now(UTC)

    def activate(self) -> None:
        self.status = OrganizationStatus.ACTIVE.value
        self.updated_at = datetime.now(UTC)


@dataclass
class OrganizationMembership:
    id: str
    organization_id: str
    user_id: str
    role: str = MembershipRole.STUDENT.value
    status: str = MembershipStatus.ACTIVE.value
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def is_active(self) -> bool:
        return self.status == MembershipStatus.ACTIVE.value

    def can_administer(self) -> bool:
        return self.is_active() and self.role == MembershipRole.ORGANIZATION_ADMIN.value

    def can_teach(self) -> bool:
        return self.is_active() and self.role in (
            MembershipRole.ORGANIZATION_ADMIN.value,
            MembershipRole.TEACHER.value,
        )


@dataclass
class OrganizationInvitation:
    id: str
    organization_id: str
    email: str
    role: str = MembershipRole.STUDENT.value
    token_hash: str = ""
    status: str = InvitationStatus.PENDING.value
    expires_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    invited_by: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def is_expired(self, now: datetime | None = None) -> bool:
        current_time = now or datetime.now(UTC)
        expires = self.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=UTC)
        if current_time.tzinfo is None:
            current_time = current_time.replace(tzinfo=UTC)
        return current_time > expires

    def is_valid(self) -> bool:
        return self.status == InvitationStatus.PENDING.value and not self.is_expired()
