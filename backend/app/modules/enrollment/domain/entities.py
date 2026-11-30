from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum


class MembershipStatus(StrEnum):
    ACTIVE = "active"
    REMOVED = "removed"
    LEFT = "left"
    SUSPENDED = "suspended"
    COMPLETED = "completed"


class JoinRequestStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


@dataclass
class ClassMembership:
    id: str
    class_id: str
    teacher_id: str
    student_id: str
    status: str = MembershipStatus.ACTIVE.value
    joined_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    removed_at: datetime | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def is_active(self) -> bool:
        return self.status == MembershipStatus.ACTIVE.value

    def mark_removed(self) -> None:
        self.status = MembershipStatus.REMOVED.value
        self.removed_at = datetime.now(UTC)
        self.updated_at = datetime.now(UTC)

    def mark_left(self) -> None:
        self.status = MembershipStatus.LEFT.value
        self.removed_at = datetime.now(UTC)
        self.updated_at = datetime.now(UTC)


@dataclass
class ClassJoinRequest:
    id: str
    class_id: str
    teacher_id: str
    student_id: str
    status: str = JoinRequestStatus.PENDING.value
    responded_at: datetime | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def is_pending(self) -> bool:
        return self.status == JoinRequestStatus.PENDING.value

    def accept(self) -> None:
        self.status = JoinRequestStatus.ACCEPTED.value
        self.responded_at = datetime.now(UTC)
        self.updated_at = datetime.now(UTC)

    def reject(self) -> None:
        self.status = JoinRequestStatus.REJECTED.value
        self.responded_at = datetime.now(UTC)
        self.updated_at = datetime.now(UTC)

    def cancel(self) -> None:
        self.status = JoinRequestStatus.CANCELLED.value
        self.responded_at = datetime.now(UTC)
        self.updated_at = datetime.now(UTC)
