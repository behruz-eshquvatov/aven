from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum


class ClassroomStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    ARCHIVED = "archived"


@dataclass
class Classroom:
    id: str
    name: str
    teacher_id: str
    organization_id: str | None = None
    description: str = ""
    start_time: str = ""
    status: str = ClassroomStatus.ACTIVE.value
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def is_active(self) -> bool:
        return self.status == ClassroomStatus.ACTIVE.value

    def is_archived(self) -> bool:
        return self.status == ClassroomStatus.ARCHIVED.value

    def archive(self) -> None:
        self.status = ClassroomStatus.ARCHIVED.value
        self.updated_at = datetime.now(UTC)

    def deactivate(self) -> None:
        self.status = ClassroomStatus.INACTIVE.value
        self.updated_at = datetime.now(UTC)
