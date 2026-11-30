import math
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict, JsonValue
from pydantic.alias_generators import to_camel

from app.modules.assignments.application.dtos import (
    LegacyClassroomTaskAttemptDTO,
    ResultsCenterAttemptDetailDTO,
)
from app.modules.assignments.application.result_history import (
    InvalidTaskResultQuery,
    TaskResultNotFound,
)
from app.modules.assignments.application.results_center import (
    ResultsCenter,
    WritingAnalysisLookup,
    _center_attempt,
)
from app.modules.assignments.application.task_attempts import _number, _submitted_at


class TeacherAttemptModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class TeacherLegacyAttemptRow(TeacherAttemptModel):
    id: str
    task_type: str | None = None
    task_ref_id: str | None = None
    task_label: str
    score_display: str
    score: dict[str, JsonValue] | None = None
    submitted_at: str | None = None
    total_time_spent_seconds: int | float
    attempt_number: int | float
    source_type: str
    attempt_category: str


class TeacherLegacyAttemptTask(TeacherAttemptModel):
    task_type: str | None = None
    task_ref_id: str | None = None
    source_type: str | None = None
    title: str | None = None


class TeacherLegacyAttemptFallback(TeacherAttemptModel):
    active_attempt: LegacyClassroomTaskAttemptDTO
    task: TeacherLegacyAttemptTask


class TeacherAttemptReader(Protocol):
    async def list_teacher_attempt_rows(self, student_id: str) -> list[dict[str, Any]]: ...

    async def get_teacher_attempt_record(
        self, student_id: str, attempt_id: str
    ) -> dict[str, Any] | None: ...


def _score_display(score: dict[str, Any]) -> str:
    band = _number(score, "band") if score.get("band") is not None else None
    if band is not None:
        rounded = Decimal.from_float(band).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
        return f"{rounded} band"
    if score.get("correctCount") is not None and score.get("totalQuestions"):
        return f"{score['correctCount']}/{score['totalQuestions']}"
    percentage = _number(score, "percentage") if score.get("percentage") is not None else None
    return f"{math.floor(percentage + 0.5)}%" if percentage is not None else "Completed"


def _row(document: dict[str, Any]) -> TeacherLegacyAttemptRow:
    score = document.get("score")
    task_type = str(document.get("taskType") or "")
    optional = {key: document[key] for key in ("taskType", "taskRefId", "score") if key in document}
    if date := _submitted_at(document.get("submittedAt") or document.get("createdAt")):
        optional["submittedAt"] = date
    return TeacherLegacyAttemptRow(
        id=str(document["_id"]),
        task_label=document.get("taskLabel")
        or task_type.replace("_", " ").title()
        or "Task Attempt",
        score_display=_score_display(score if isinstance(score, dict) else {}),
        total_time_spent_seconds=document.get("totalTimeSpentSeconds") or 0,
        attempt_number=document.get("attemptNumber") or 1,
        source_type=document.get("sourceType") or "",
        attempt_category=document.get("attemptCategory") or "additional",
        **optional,
    )


class TeacherTaskAttemptHistory:
    def __init__(
        self, attempts: TeacherAttemptReader, results: ResultsCenter, writing: WritingAnalysisLookup
    ):
        self.attempts = attempts
        self.results = results
        self.writing = writing

    async def list_attempts(self, student_id: str) -> list[TeacherLegacyAttemptRow]:
        return [
            _row(document) for document in await self.attempts.list_teacher_attempt_rows(student_id)
        ]

    async def get_attempt_detail(
        self, student_id: str, student_email: str, attempt_id: str
    ) -> ResultsCenterAttemptDetailDTO | TeacherLegacyAttemptFallback | None:
        document = await self.attempts.get_teacher_attempt_record(student_id, attempt_id)
        if document is None:
            return None
        if document.get("status") == "completed" and document.get("taskRefId"):
            group_id = _center_attempt(document).group_id
            try:
                return await self.results.get_group_attempt_detail(
                    student_id,
                    student_email,
                    group_id,
                    str(document["_id"]),
                    self.writing,
                    exact_id=True,
                )
            except (TaskResultNotFound, InvalidTaskResultQuery):
                pass
        if not document.get("status"):
            document["status"] = "completed"
        active = LegacyClassroomTaskAttemptDTO.model_validate(document)
        task_fields = {
            key: document[key] for key in ("taskType", "taskRefId", "sourceType") if key in document
        }
        title = active.task_label or active.task_type
        if title:
            task_fields["title"] = title
        return TeacherLegacyAttemptFallback(
            active_attempt=active, task=TeacherLegacyAttemptTask(**task_fields)
        )
