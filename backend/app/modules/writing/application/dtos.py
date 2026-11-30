from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, JsonValue
from pydantic.alias_generators import to_camel

from app.modules.writing.domain.entities import (
    CriteriaFeedback,
    CriteriaScores,
    DetectionItem,
    DiagnosisDetail,
    ExamModule,
    SubmissionSource,
    VisualAsset,
    WritingTaskType,
)


class LegacyWritingAnalysisDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    id: str
    status: str
    overall_band: float | None
    summary: str
    diagnosis: dict[str, JsonValue] | list[JsonValue]
    criteria_scores: dict[str, JsonValue] | list[JsonValue]
    words_count: float | None
    time_spent_seconds: float | None
    submitted_at: str | None
    failure_reason: str


class SubmitEssayCommand(BaseModel):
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
    duration_seconds: int = 0
    remaining_seconds_at_submit: int = 0
    time_spent_seconds: int = 0
    source: SubmissionSource = SubmissionSource.MANUAL
    attempt_category: str = ""
    source_type: str = ""
    idempotency_key: str | None = None


class EvaluationRequestDTO(BaseModel):
    """Normalized input contract to the AI evaluation provider."""

    evaluation_job_id: str
    submission_id: str
    task_type: WritingTaskType
    exam_module: ExamModule = ExamModule.ACADEMIC
    essay_text: str
    word_count: int
    question_prompt: str
    task_instruction: str = ""
    task_category: str = ""
    visual_asset: VisualAsset | None = None
    rubric_version: str = "2026.1"
    configuration: dict[str, Any] = Field(default_factory=dict)


class EvaluationResponseDTO(BaseModel):
    """Normalized output contract from the AI evaluation provider."""

    model_name: str
    model_version: str = "1.0.0"
    provider_name: str
    criteria_scores: CriteriaScores
    criteria_feedback: CriteriaFeedback
    summary: str
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    diagnosis: DiagnosisDetail = Field(default_factory=DiagnosisDetail)
    detections: list[DetectionItem] = Field(default_factory=list)
    raw_provider_payload: dict[str, Any] = Field(default_factory=dict)


class WritingSubmissionDTO(BaseModel):
    id: str
    student_id: str
    student_email: str
    organization_id: str | None
    task_type: WritingTaskType
    task_ref_id: str
    task_label: str
    question: str
    question_topic: str
    question_meta: list[str]
    visual_asset: VisualAsset | None
    essay_text: str
    words_count: int
    duration_seconds: int
    remaining_seconds_at_submit: int
    time_spent_seconds: int
    source: SubmissionSource
    attempt_category: str
    source_type: str
    attempt_number: int = 1
    submitted_at: datetime


class WritingEvaluationResultDTO(BaseModel):
    id: str
    submission_id: str
    job_id: str
    student_id: str
    organization_id: str | None
    task_type: WritingTaskType
    model_name: str
    model_version: str
    provider_name: str
    rubric_version: str
    overall_band: float
    criteria_scores: CriteriaScores
    criteria_feedback: CriteriaFeedback
    summary: str
    strengths: list[str]
    weaknesses: list[str]
    suggestions: list[str]
    diagnosis: DiagnosisDetail
    detections: list[DetectionItem]
    evaluated_at: datetime


class TeacherReviewCommand(BaseModel):
    submission_id: str
    teacher_id: str
    teacher_email: str = ""
    reviewer_role: str = "teacher"
    organization_id: str | None = None
    overall_band_override: float | None = None
    criteria_overrides: dict[str, float] = Field(default_factory=dict)
    feedback: str


class TeacherReviewDTO(BaseModel):
    id: str
    submission_id: str
    evaluation_result_id: str
    teacher_id: str
    teacher_email: str
    organization_id: str | None
    overall_band_override: float | None
    criteria_overrides: dict[str, float]
    feedback: str
    reviewed_at: datetime


class WritingAnalysisResponseDTO(BaseModel):
    """
    Combined response DTO matching legacy frontend expectations.

    Ensures 100% backward compatibility with React pages
    (StudentWritingTask1TaskPage, StudentWritingTask2TaskPage, StudentWritingTask2ResultPage).
    """

    model_config = ConfigDict(populate_by_name=True)

    id: str
    student_user_id: str = Field(alias="studentUserId")
    student_email: str = Field(default="", alias="studentEmail")
    task_type: str = Field(alias="taskType")
    task_ref_id: str = Field(alias="taskRefId")
    task_label: str = Field(default="", alias="taskLabel")
    set_id: str = Field(alias="setId")
    source: str = "manual"
    submitted_at: datetime = Field(alias="submittedAt")
    question: str
    question_topic: str = Field(default="", alias="questionTopic")
    question_meta: list[str] = Field(default_factory=list, alias="questionMeta")
    visual_asset: VisualAsset | None = Field(default=None, alias="visualAsset")
    essay_text: str = Field(alias="essayText")
    words_count: int = Field(alias="wordsCount")
    duration_seconds: int = Field(default=0, alias="durationSeconds")
    remaining_seconds_at_submit: int = Field(default=0, alias="remainingSecondsAtSubmit")
    time_spent_seconds: int = Field(default=0, alias="timeSpentSeconds")
    status: str
    ai_model: str = Field(default="", alias="aiModel")
    overall_band: float | None = Field(default=None, alias="overallBand")
    criteria_scores: dict[str, float | None] = Field(default_factory=dict, alias="criteriaScores")
    criteria_feedback: dict[str, str] = Field(default_factory=dict, alias="criteriaFeedback")
    summary: str = ""
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    diagnosis: dict[str, list[str]] = Field(default_factory=dict)
    detections: list[dict[str, Any]] = Field(default_factory=list)
    failure_reason: str = Field(default="", alias="failureReason")
    teacher_review: TeacherReviewDTO | None = Field(default=None, alias="teacherReview")
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC), alias="createdAt")
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC), alias="updatedAt")
