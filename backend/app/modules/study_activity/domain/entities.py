from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any


class StudyActivityType(StrEnum):
    ASSIGNMENT_VIEWED = "assignment_viewed"
    ASSIGNMENT_STARTED = "assignment_started"
    ASSIGNMENT_COMPLETED = "assignment_completed"
    READING_PRACTICE_COMPLETED = "reading_practice_completed"
    LISTENING_PRACTICE_COMPLETED = "listening_practice_completed"
    WRITING_SUBMITTED = "writing_submitted"
    EXAMINATION_COMPLETED = "examination_completed"
    LEARNING_SESSION_STARTED = "learning_session_started"
    LEARNING_SESSION_ENDED = "learning_session_ended"
    STUDY_VISIT = "study_visit"


@dataclass
class StudyActivityEvent:
    id: str
    student_id: str
    organization_id: str | None = None
    event_type: str = StudyActivityType.STUDY_VISIT.value
    source_resource_type: str | None = None
    source_resource_id: str | None = None
    duration_minutes: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    recorded_at: datetime = field(default_factory=lambda: datetime.now(UTC))
