from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class WritingTaskType(StrEnum):
    TASK_1 = "writing_task1"
    TASK_1_GT = "writing_task1_gt"
    TASK_2 = "writing_task2"


class ExamModule(StrEnum):
    ACADEMIC = "academic"
    GENERAL_TRAINING = "general_training"


class SubmissionSource(StrEnum):
    MANUAL = "manual"
    AUTO = "auto"
    FOCUS_LOST = "focus-lost"
    PAGE_HIDE = "page-hide"
    LEAVE_PAGE = "leave-page"
    BEFORE_UNLOAD = "before-unload"
    DEVTOOLS = "devtools"


class EvaluationJobStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class VisualAsset(BaseModel):
    image_id: str = ""
    url: str = ""


class CriteriaScores(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    task_achievement: float | None = Field(default=None, alias="taskAchievement")
    task_response: float | None = Field(default=None, alias="taskResponse")
    coherence_cohesion: float = Field(alias="coherenceCohesion")
    lexical_resource: float = Field(alias="lexicalResource")
    grammatical_range_accuracy: float = Field(alias="grammaticalRangeAccuracy")


class CriteriaFeedback(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    task_achievement: str = Field(default="", alias="taskAchievement")
    task_response: str = Field(default="", alias="taskResponse")
    coherence_cohesion: str = Field(default="", alias="coherenceCohesion")
    lexical_resource: str = Field(default="", alias="lexicalResource")
    grammatical_range_accuracy: str = Field(default="", alias="grammaticalRangeAccuracy")


class DetectionItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    category: str = ""
    label: str = ""
    line: str = ""
    issue: str = ""
    why_it_hurts_band: str = Field(default="", alias="whyItHurtsBand")
    fix: str = ""
    wrong_text: str = Field(default="", alias="wrongText")
    corrected_text: str = Field(default="", alias="correctedText")


class DiagnosisDetail(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    task_issues: list[str] = Field(default_factory=list, alias="taskIssues")
    coherence_issues: list[str] = Field(default_factory=list, alias="coherenceIssues")
    lexical_issues: list[str] = Field(default_factory=list, alias="lexicalIssues")
    grammar_issues: list[str] = Field(default_factory=list, alias="grammarIssues")


class WritingSubmission(BaseModel):
    """Immutable snapshot of student submitted writing essay."""

    id: str
    student_id: str
    student_email: str = ""
    organization_id: str | None = None
    task_type: WritingTaskType
    task_ref_id: str
    task_label: str = ""
    question: str
    question_topic: str = ""
    question_meta: list[str] = Field(default_factory=list)
    visual_asset: VisualAsset | None = None
    essay_text: str
    words_count: int
    duration_seconds: int = 0
    remaining_seconds_at_submit: int = 0
    time_spent_seconds: int = 0
    source: SubmissionSource = SubmissionSource.MANUAL
    attempt_category: str = ""
    source_type: str = ""
    attempt_number: int = 1
    submitted_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class EvaluationJob(BaseModel):
    """Lifecycle tracking for asynchronous writing evaluation."""

    id: str
    submission_id: str
    student_id: str
    organization_id: str | None = None
    status: EvaluationJobStatus = EvaluationJobStatus.PENDING
    attempt_count: int = 0
    max_attempts: int = 3
    idempotency_key: str
    provider_name: str = ""
    model_name: str = ""
    worker_id: str | None = None
    lease_token: str | None = None
    lease_version: int = 0
    lease_expires_at: datetime | None = None
    evaluation_result_id: str | None = None
    durable_result_payload: dict[str, Any] | None = None
    error_message: str | None = None
    locked_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    def mark_processing(
        self,
        provider_name: str = "",
        model_name: str = "",
        worker_id: str = "",
        lease_token: str | None = None,
        lease_version: int = 0,
        lease_expires_at: datetime | None = None,
    ) -> None:
        self.status = EvaluationJobStatus.PROCESSING
        self.attempt_count += 1
        self.locked_at = datetime.now(UTC)
        if worker_id:
            self.worker_id = worker_id
        if lease_token:
            self.lease_token = lease_token
        if lease_version:
            self.lease_version = lease_version
        if lease_expires_at:
            self.lease_expires_at = lease_expires_at
        if provider_name:
            self.provider_name = provider_name
        if model_name:
            self.model_name = model_name
        self.updated_at = datetime.now(UTC)

    def mark_completed(self, evaluation_result_id: str | None = None) -> None:
        self.status = EvaluationJobStatus.COMPLETED
        if evaluation_result_id:
            self.evaluation_result_id = evaluation_result_id
        self.error_message = None
        self.completed_at = datetime.now(UTC)
        self.updated_at = datetime.now(UTC)

    def mark_failed(self, error: str) -> None:
        self.status = EvaluationJobStatus.FAILED
        self.error_message = error
        self.updated_at = datetime.now(UTC)

    def can_retry(self) -> bool:
        return self.status == EvaluationJobStatus.FAILED and self.attempt_count < self.max_attempts


class WritingEvaluationResult(BaseModel):
    """Authoritative evaluated result generated by AI evaluator and scored by domain rules."""

    id: str
    submission_id: str
    job_id: str
    student_id: str
    organization_id: str | None = None
    task_type: WritingTaskType
    model_name: str
    model_version: str = "1.0.0"
    provider_name: str
    rubric_version: str = "2026.1"
    lease_version: int = 1
    overall_band: float
    criteria_scores: CriteriaScores
    criteria_feedback: CriteriaFeedback
    summary: str = ""
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    diagnosis: DiagnosisDetail = Field(default_factory=DiagnosisDetail)
    detections: list[DetectionItem] = Field(default_factory=list)
    raw_provider_payload: dict[str, Any] = Field(default_factory=dict)
    evaluated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class TeacherReview(BaseModel):
    """Human teacher inspection, feedback, or score override."""

    id: str
    submission_id: str
    evaluation_result_id: str
    teacher_id: str
    teacher_email: str = ""
    organization_id: str | None = None
    overall_band_override: float | None = None
    criteria_overrides: dict[str, float] = Field(default_factory=dict)
    feedback: str = ""
    reviewed_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
