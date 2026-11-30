from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, JsonValue
from pydantic.alias_generators import to_camel

from app.modules.writing.public import LegacyWritingAnalysisDTO


class TaskAttemptScoreDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    band: float | None
    percentage: float | None
    correct_count: float | None
    incorrect_count: float | None
    total_questions: float | None


class LegacyClassroomTaskAttemptDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    id: str = Field(alias="_id")
    student_user_id: str
    student_email: str | None = None
    attempt_category: str | None = None
    source_type: str | None = None
    status: str
    unit_id: str | None = None
    unit_title: str | None = None
    unit_order: int | float | None = None
    unit_task_order: int | float | None = None
    unit_task_ref: str | None = None
    task_type: str | None = None
    task_ref_id: str | None = None
    task_label: str | None = None
    attempt_number: int | float | None = None
    submit_reason: str | None = None
    force_reason: str | None = None
    is_auto_submitted: bool | None = None
    total_time_spent_seconds: int | float | None = None
    score: dict[str, JsonValue] | None = None
    unit_breakdown: list[dict[str, JsonValue]] | None = None
    payload: JsonValue = None
    source_refs: dict[str, JsonValue] | None = None
    submitted_at: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    version: int | None = Field(default=None, alias="__v")


class AdditionalTaskCompletionDTO(BaseModel):
    task_ref_id: str
    completed_at: str | None
    attempt_number: float | None


class TaskAttemptSummaryDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    id: str
    attempt_category: str
    source_type: str
    status: str
    unit_id: str
    unit_title: str
    unit_order: float
    unit_task_order: float | None
    unit_task_ref: str
    task_type: str
    task_ref_id: str
    task_label: str
    attempt_number: float
    submit_reason: str
    force_reason: str
    is_auto_submitted: bool
    submitted_at: str | None
    total_time_spent_seconds: int
    total_time_spent_label: str
    score: TaskAttemptScoreDTO


class TaskAttemptPaginationDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    page: int
    limit: int
    total_pages: int


class TaskAttemptsDTO(BaseModel):
    count: int
    total: int
    pagination: TaskAttemptPaginationDTO
    attempts: list[TaskAttemptSummaryDTO]


class RecentCompletedTaskDTO(TaskAttemptSummaryDTO):
    title: str
    detail: str
    to: str


class RecentCompletedTasksDTO(BaseModel):
    count: int
    items: list[RecentCompletedTaskDTO]


class ResultHistoryFilterDTO(BaseModel):
    key: str
    label: str
    count: int


class ResultHistoryAttemptDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    attempt_number: float
    score_label: str
    submitted_at: str | None
    total_time_spent_seconds: int
    total_time_spent_label: str
    to: str
    analysis_id: str
    is_latest: bool


class ResultHistoryGroupDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    key: str
    task_type: str
    task_ref_id: str
    source_type: str
    category: str
    category_label: str
    task_mode: str
    title: str
    attempts_count: int
    latest_attempt_number: float
    latest_score_label: str
    latest_submitted_at: str | None
    latest_time_spent_seconds: int
    latest_time_spent_label: str
    latest_band: float
    latest_percentage: float
    open_latest_to: str
    attempts_preview: list[ResultHistoryAttemptDTO]


class ResultHistoryDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    active_category: str
    filters: list[ResultHistoryFilterDTO]
    count: int
    groups: list[ResultHistoryGroupDTO]


class IncorrectResultItemDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    section: str
    question_family: str
    block_type: str
    block_id: str
    block_title: str
    question_number: float | None
    student_answer: str
    accepted_answers: list[str]


class ResultEvaluationCountsDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    total_questions: int
    correct_count: int
    incorrect_count: int
    percentage: int


class ResultEvaluationDTO(ResultEvaluationCountsDTO):
    incorrect_items: list[IncorrectResultItemDTO]


class ResultPassageTimingDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    passage_number: float
    time_spent_seconds: int


class ResultBlockFieldsDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    block_id: str
    section: str
    question_family: str
    block_type: str
    block_title: str
    correct_count: int
    total_questions: int
    percentage: int


class ResultBlockDTO(ResultBlockFieldsDTO):
    incorrect_items: list[IncorrectResultItemDTO]


class ResultPayloadFieldsDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    route: str
    practice_key: str
    part_number: float | None
    passage_timing: list[ResultPassageTimingDTO]


class ResultPayloadSummaryDTO(ResultPayloadFieldsDTO):
    evaluation: ResultEvaluationDTO
    block_results: list[ResultBlockDTO]


class TaskResultAttemptDTO(TaskAttemptSummaryDTO):
    title: str
    base_title: str
    score_label: str
    category: str
    group_source_type: str
    payload_summary: ResultPayloadSummaryDTO
    to: str
    analysis_id: str


class TaskResultMetadataDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    task_type: str
    task_ref_id: str
    source_type: str
    category: str
    category_label: str
    task_mode: str
    title: str
    attempts_count: int
    latest_attempt_number: float
    latest_submitted_at: str | None
    latest_score_label: str


class TaskResultDetailDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    task: TaskResultMetadataDTO
    active_attempt_number: float
    active_attempt: TaskResultAttemptDTO
    attempts: list[TaskResultAttemptDTO]


class ResultsCenterAnswerDTO(IncorrectResultItemDTO):
    is_correct: bool


class ResultsCenterEvaluationDTO(ResultEvaluationCountsDTO):
    band: float | None
    answer_items: list[ResultsCenterAnswerDTO]
    incorrect_items: list[ResultsCenterAnswerDTO]


class ResultsCenterBlockDTO(ResultBlockFieldsDTO):
    answer_items: list[ResultsCenterAnswerDTO]
    incorrect_items: list[ResultsCenterAnswerDTO]


class ResultsCenterPayloadDTO(ResultPayloadFieldsDTO):
    words_count: float | None
    evaluation: ResultsCenterEvaluationDTO
    block_results: list[ResultsCenterBlockDTO]
    analysis_summary: str
    diagnosis: dict[str, JsonValue] | list[JsonValue]
    analysis_status: str


class ResultsCenterNavigationDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    type: str
    route: str
    analysis_id: str


class ResultsCenterTaskDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    task_group_id: str
    task_category: str
    task_category_label: str
    task_type: str
    task_ref_id: str
    source_type: str
    readable_title: str
    task_mode: str
    task_meta: dict[str, str | float | None]


class ResultsCenterAttemptDTO(ResultsCenterTaskDTO):
    attempt_id: str
    original_source_type: str
    attempt_category: str
    status: str
    attempt_number: float
    group_attempt_number: int
    submit_reason: str
    force_reason: str
    is_auto_submitted: bool
    submitted_at: str | None
    total_time_spent_seconds: int
    total_time_spent_label: str
    score: TaskAttemptScoreDTO
    score_label: str
    payload_summary: ResultsCenterPayloadDTO
    analysis_id: str
    source_refs: dict[str, JsonValue]
    navigation: ResultsCenterNavigationDTO


class ResultsCenterGroupAttemptsDTO(ResultsCenterTaskDTO):
    attempt_count: int
    attempt_category_breakdown: dict[str, int]
    latest_attempt: ResultsCenterAttemptDTO
    attempts: list[ResultsCenterAttemptDTO]


class ResultsCenterGroupDTO(ResultsCenterGroupAttemptsDTO):
    latest_score: TaskAttemptScoreDTO
    latest_score_label: str
    latest_time_spent_seconds: int
    latest_submitted_at: str | None
    navigation: ResultsCenterNavigationDTO


class ResultsCenterAttemptReferenceDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    attempt_id: str
    group_attempt_number: int
    attempt_number: float


class ResultsCenterActiveAttemptDTO(ResultsCenterAttemptDTO):
    writing_analysis: LegacyWritingAnalysisDTO | None


class ResultsCenterWeakAreaDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    label: str
    incorrect_count: int


class ResultsCenterDetailSummaryDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    evaluation: ResultsCenterEvaluationDTO
    passage_timing: list[ResultPassageTimingDTO]
    block_results: list[ResultsCenterBlockDTO]
    weak_areas: list[ResultsCenterWeakAreaDTO]


class ResultsCenterAttemptDetailDTO(ResultsCenterGroupAttemptsDTO):
    active_attempt_ref: ResultsCenterAttemptReferenceDTO
    active_attempt: ResultsCenterActiveAttemptDTO
    detail_summary: ResultsCenterDetailSummaryDTO


class WritingResultRedirectDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    task_group_id: str
    task_category: str
    task_ref_id: str
    attempt_id: str
    group_attempt_number: int
    analysis_id: str
    route: str


class ResultsCenterDTO(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    active_filter: str
    filters: list[ResultHistoryFilterDTO]
    count: int
    groups: list[ResultsCenterGroupDTO]


class AssignmentDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(..., alias="_id", serialization_alias="_id")
    classroom_id: str = Field(..., alias="classId")
    teacher_id: str = Field(..., alias="teacherId")
    organization_id: str | None = Field(None, alias="organizationId")
    title: str
    instructions: str = ""
    assignment_type: str = Field("general", alias="assignmentType")
    content_ref_id: str | None = Field(None, alias="contentRefId")
    due_at: datetime | None = Field(None, alias="dueAt")
    status: str = "published"
    created_at: datetime | None = Field(None, alias="createdAt")
    updated_at: datetime | None = Field(None, alias="updatedAt")


class DailyTaskUnitDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(..., alias="_id", serialization_alias="_id")
    title: str
    order: int = 1
    status: str = "draft"
    tasks: list[dict[str, Any]] = Field(default_factory=list)


class CreateAssignmentCommand(BaseModel):
    classroom_id: str
    teacher_id: str
    organization_id: str | None = None
    title: str
    instructions: str = ""
    assignment_type: str = "general"
    content_ref_id: str | None = None
    due_at: datetime | None = None
    status: str = "published"


class UpdateAssignmentCommand(BaseModel):
    assignment_id: str
    teacher_id: str
    title: str | None = None
    instructions: str | None = None
    due_at: datetime | None = None
    status: str | None = None
