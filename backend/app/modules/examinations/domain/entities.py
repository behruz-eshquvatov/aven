from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any


class AttemptStatus(StrEnum):
    IN_PROGRESS = "in_progress"
    SUBMITTED = "submitted"
    EXPIRED = "expired"


class SectionType(StrEnum):
    LISTENING = "listening"
    READING = "reading"
    WRITING = "writing"
    SPEAKING = "speaking"


@dataclass(frozen=True)
class QuestionSnapshotItem:
    question_id: str
    question_number: int
    block_id: str
    part_number: int | None
    block_type: str
    question_family: str
    instruction: str | None
    max_words: int | None
    display_title: str | None
    options: list[Any] = field(default_factory=list)
    accepted_answers: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class QuestionResultItem:
    question_id: str
    question_number: int
    student_answer: str | list[str]
    accepted_answers: list[str]
    is_correct: bool


@dataclass(frozen=True)
class ExaminationEvaluation:
    raw_score: int
    total_questions: int
    percentage: float
    band_score: float
    incorrect_count: int
    incorrect_question_numbers: list[int]
    results: list[QuestionResultItem]


@dataclass
class ExaminationAttempt:
    id: str
    student_id: str
    organization_id: str | None
    assignment_id: str | None
    test_id: str
    test_title: str
    section: SectionType
    status: AttemptStatus
    attempt_number: int
    duration_seconds: int
    grace_period_seconds: int
    started_at: datetime
    expires_at: datetime
    submitted_at: datetime | None
    submit_reason: str | None
    question_snapshot: list[QuestionSnapshotItem]
    saved_answers: dict[str, Any] = field(default_factory=dict)
    evaluation: ExaminationEvaluation | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def is_active(self) -> bool:
        return self.status == AttemptStatus.IN_PROGRESS

    def is_expired(self, now: datetime) -> bool:
        if self.status == AttemptStatus.EXPIRED:
            return True
        if self.status != AttemptStatus.IN_PROGRESS:
            return False
        # Consider grace period for expiration
        effective_deadline = self.expires_at.timestamp() + self.grace_period_seconds
        return now.timestamp() > effective_deadline

    def calculate_remaining_seconds(self, now: datetime) -> int:
        if self.status != AttemptStatus.IN_PROGRESS:
            return 0
        rem = int(self.expires_at.timestamp() - now.timestamp())
        return max(0, rem)

    def can_modify_answers(self, now: datetime) -> bool:
        if not self.is_active():
            return False
        return not self.is_expired(now)

    def save_answer(self, question_id: str, value: Any, now: datetime) -> None:
        if not self.can_modify_answers(now):
            raise ValueError(f"Attempt '{self.id}' cannot be modified in status '{self.status}'.")
        self.saved_answers[question_id] = value
        self.updated_at = now

    def mark_expired(self, evaluation: ExaminationEvaluation, now: datetime) -> None:
        self.status = AttemptStatus.EXPIRED
        self.submit_reason = "timer-expired"
        self.submitted_at = now
        self.evaluation = evaluation
        self.updated_at = now

    def mark_submitted(self, evaluation: ExaminationEvaluation, reason: str, now: datetime) -> None:
        self.status = AttemptStatus.SUBMITTED
        self.submit_reason = reason or "manual"
        self.submitted_at = now
        self.evaluation = evaluation
        self.updated_at = now
