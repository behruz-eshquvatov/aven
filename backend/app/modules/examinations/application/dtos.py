from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.modules.examinations.domain.entities import SectionType


class CoreExamDTO(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        str_strip_whitespace=True,
        extra="ignore",
    )


class PublicQuestionSnapshotDTO(CoreExamDTO):
    question_id: str = Field(alias="questionId")
    question_number: int = Field(alias="questionNumber")
    block_id: str = Field(alias="blockId")
    part_number: int | None = Field(default=None, alias="partNumber")
    block_type: str = Field(alias="blockType")
    question_family: str = Field(alias="questionFamily")
    instruction: str | None = None
    max_words: int | None = Field(default=None, alias="maxWords")
    display_title: str | None = Field(default=None, alias="displayTitle")
    options: list[Any] = Field(default_factory=list)


class AttemptDetailDTO(CoreExamDTO):
    id: str
    student_id: str = Field(alias="studentId")
    test_id: str = Field(alias="testId")
    test_title: str = Field(alias="testTitle")
    section: str
    status: str
    attempt_number: int = Field(alias="attemptNumber")
    duration_seconds: int = Field(alias="durationSeconds")
    remaining_seconds: int = Field(alias="remainingSeconds")
    server_time: datetime = Field(alias="serverTime")
    started_at: datetime = Field(alias="startedAt")
    expires_at: datetime = Field(alias="expiresAt")
    submitted_at: datetime | None = Field(default=None, alias="submittedAt")
    submit_reason: str | None = Field(default=None, alias="submitReason")
    saved_answers: dict[str, Any] = Field(default_factory=dict, alias="savedAnswers")
    questions: list[PublicQuestionSnapshotDTO] = Field(default_factory=list)


class QuestionResultDTO(CoreExamDTO):
    question_id: str = Field(alias="questionId")
    question_number: int = Field(alias="questionNumber")
    student_answer: Any = Field(alias="studentAnswer")
    accepted_answers: list[str] = Field(default_factory=list, alias="acceptedAnswers")
    is_correct: bool = Field(alias="isCorrect")


class ExaminationEvaluationDTO(CoreExamDTO):
    raw_score: int = Field(alias="rawScore")
    total_questions: int = Field(alias="totalQuestions")
    percentage: float
    band_score: float = Field(alias="bandScore")
    incorrect_count: int = Field(alias="incorrectCount")
    incorrect_question_numbers: list[int] = Field(
        default_factory=list, alias="incorrectQuestionNumbers"
    )
    results: list[QuestionResultDTO] = Field(default_factory=list)


class AttemptResultDTO(CoreExamDTO):
    id: str
    student_id: str = Field(alias="studentId")
    test_id: str = Field(alias="testId")
    test_title: str = Field(alias="testTitle")
    section: str
    status: str
    attempt_number: int = Field(alias="attemptNumber")
    submitted_at: datetime | None = Field(default=None, alias="submittedAt")
    submit_reason: str | None = Field(default=None, alias="submitReason")
    evaluation: ExaminationEvaluationDTO


class StartAttemptCommand(CoreExamDTO):
    test_id: str
    student_id: str
    section: SectionType = SectionType.LISTENING
    organization_id: str | None = None
    assignment_id: str | None = None
    duration_seconds: int | None = None


class SaveAnswersCommand(CoreExamDTO):
    attempt_id: str
    student_id: str
    answers: dict[str, Any]


class SubmitAttemptCommand(CoreExamDTO):
    attempt_id: str
    student_id: str
    submit_reason: str = "manual"
    final_answers: dict[str, Any] | None = None


class TeacherAttemptSummaryDTO(CoreExamDTO):
    id: str
    student_id: str = Field(..., alias="studentId")
    test_id: str = Field(..., alias="testId")
    test_title: str = Field(..., alias="testTitle")
    section: str
    status: str
    attempt_number: int = Field(1, alias="attemptNumber")
    duration_seconds: int = Field(1800, alias="durationSeconds")
    raw_score: int | None = Field(None, alias="rawScore")
    total_questions: int | None = Field(None, alias="totalQuestions")
    band_score: float | None = Field(None, alias="bandScore")
    started_at: datetime = Field(..., alias="startedAt")
    submitted_at: datetime | None = Field(None, alias="submittedAt")
    assignment_id: str | None = Field(None, alias="assignmentId")


class TeacherAssignmentResultsDTO(CoreExamDTO):
    assignment_id: str = Field(..., alias="assignmentId")
    classroom_id: str = Field(..., alias="classroomId")
    total_attempts: int = Field(..., alias="totalAttempts")
    completed_attempts: int = Field(..., alias="completedAttempts")
    average_band_score: float | None = Field(None, alias="averageBandScore")
    attempts: list[TeacherAttemptSummaryDTO] = Field(default_factory=list)
