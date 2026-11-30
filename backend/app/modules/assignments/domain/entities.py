from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any


class AssignmentStatus(StrEnum):
    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class AssignmentType(StrEnum):
    READING = "reading"
    LISTENING = "listening"
    WRITING_TASK1 = "writing_task1"
    WRITING_TASK2 = "writing_task2"
    MOCK_EXAM = "mock_exam"
    GENERAL = "general"


@dataclass
class Assignment:
    id: str
    classroom_id: str
    teacher_id: str
    organization_id: str | None = None
    title: str = ""
    instructions: str = ""
    assignment_type: str = AssignmentType.GENERAL.value
    content_ref_id: str | None = None
    due_at: datetime | None = None
    status: str = AssignmentStatus.PUBLISHED.value
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def is_published(self) -> bool:
        return self.status == AssignmentStatus.PUBLISHED.value

    def is_archived(self) -> bool:
        return self.status == AssignmentStatus.ARCHIVED.value

    def archive(self) -> None:
        self.status = AssignmentStatus.ARCHIVED.value
        self.updated_at = datetime.now(UTC)


@dataclass
class DailyTaskUnit:
    id: str
    title: str
    order: int = 1
    status: str = "draft"
    tasks: list[dict[str, Any]] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))
