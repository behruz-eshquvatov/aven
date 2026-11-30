import math
import re
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from urllib.parse import quote

from app.modules.assignments.application.dtos import (
    AdditionalTaskCompletionDTO,
    RecentCompletedTaskDTO,
    RecentCompletedTasksDTO,
    TaskAttemptPaginationDTO,
    TaskAttemptScoreDTO,
    TaskAttemptsDTO,
    TaskAttemptSummaryDTO,
)
from app.modules.assignments.application.interfaces import StudentTaskAttemptRepository

TASK_TYPES = {"reading", "listening", "writing_task1", "writing_task2"}
ATTEMPT_CATEGORIES = {"daily", "additional"}


def _text(value: Any) -> str:
    return str(value or "").strip()


def _choice(value: Any, choices: set[str]) -> str:
    normalized = _text(value).lower()
    return normalized if normalized in choices else ""


def _source_type(value: Any) -> str:
    return re.sub(r"\s+", "_", _text(value).lower())


def _positive_int(value: str | None, default: int) -> int:
    match = re.match(r"^[+-]?[0-9]+", _text(value))
    if match:
        try:
            result = int(match[0])
            if result > 0:
                return result
        except ValueError:
            pass
    return default


def recent_completed_limit(value: str | None) -> int:
    return min(_positive_int(value, 11), 40)


def recent_completed_category(value: str | None) -> str:
    return _choice(value, ATTEMPT_CATEGORIES)


def _number(doc: dict[str, Any], key: str) -> float | None:
    if key not in doc:
        return None
    try:
        value = float(doc[key] or 0)
    except (TypeError, ValueError, OverflowError):
        return None
    return value if math.isfinite(value) else None


def _submitted_at(value: Any) -> str | None:
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except ValueError:
            return None
    if not isinstance(value, datetime):
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def latest_additional_completions(
    attempts: list[dict[str, Any]], source_type: str
) -> dict[str, AdditionalTaskCompletionDTO]:
    return {
        attempt["taskRefId"]: AdditionalTaskCompletionDTO(
            task_ref_id=attempt["taskRefId"],
            completed_at=_submitted_at(attempt.get("submittedAt") or attempt.get("createdAt")),
            attempt_number=_number(attempt, "attemptNumber") or 0,
        )
        for attempt in attempts
        if _source_type(attempt.get("sourceType")) == source_type
    }


def _summarize(attempt: dict[str, Any]) -> TaskAttemptSummaryDTO:
    score = attempt.get("score")
    if not isinstance(score, dict):
        score = {}
    seconds = max(0, math.floor((_number(attempt, "totalTimeSpentSeconds") or 0) + 0.5))
    hours, minutes = divmod(seconds // 60, 60)
    return TaskAttemptSummaryDTO(
        id=str(attempt["_id"]),
        attempt_category=_choice(attempt.get("attemptCategory"), ATTEMPT_CATEGORIES)
        or "additional",
        source_type=_source_type(attempt.get("sourceType")),
        status=_text(attempt.get("status")) or "completed",
        unit_id=str(attempt.get("unitId") or ""),
        unit_title=_text(attempt.get("unitTitle")),
        unit_order=_number(attempt, "unitOrder") or 0,
        unit_task_order=_number(attempt, "unitTaskOrder"),
        unit_task_ref=_text(attempt.get("unitTaskRef")),
        task_type=_choice(attempt.get("taskType"), TASK_TYPES),
        task_ref_id=_text(attempt.get("taskRefId")),
        task_label=_text(attempt.get("taskLabel")),
        attempt_number=_number(attempt, "attemptNumber") or 0,
        submit_reason=_text(attempt.get("submitReason")) or "manual",
        force_reason=_text(attempt.get("forceReason")),
        is_auto_submitted=bool(attempt.get("isAutoSubmitted")),
        submitted_at=_submitted_at(attempt.get("submittedAt") or attempt.get("createdAt")),
        total_time_spent_seconds=seconds,
        total_time_spent_label=f"{hours}h {minutes}m" if hours else f"{minutes}m",
        score=TaskAttemptScoreDTO(
            band=_number(score, "band"),
            percentage=_number(score, "percentage"),
            correct_count=_number(score, "correctCount"),
            incorrect_count=_number(score, "incorrectCount"),
            total_questions=_number(score, "totalQuestions"),
        ),
    )


class ListStudentTaskAttemptsUseCase:
    def __init__(self, repository: StudentTaskAttemptRepository):
        self.repository = repository

    async def execute(
        self,
        student_id: str,
        *,
        page: str | None,
        limit: str | None,
        attempt_category: str | None,
        task_type: str | None,
        task_ref_id: str | None,
        source_type: str | None,
    ) -> TaskAttemptsDTO:
        page_size = min(_positive_int(limit, 20), 100)
        filters = {
            "attemptCategory": _choice(attempt_category, ATTEMPT_CATEGORIES),
            "taskType": _choice(task_type, TASK_TYPES),
            "taskRefId": _text(task_ref_id),
            "sourceType": _source_type(source_type),
        }
        filters = {key: value for key, value in filters.items() if value}
        total = await self.repository.count(student_id, filters)
        total_pages = max(1, (total + page_size - 1) // page_size)
        current_page = min(_positive_int(page, 1), total_pages)
        records = await self.repository.list_page(
            student_id, filters, offset=(current_page - 1) * page_size, limit=page_size
        )
        return TaskAttemptsDTO(
            count=len(records),
            total=total,
            pagination=TaskAttemptPaginationDTO(
                page=current_page, limit=page_size, total_pages=total_pages
            ),
            attempts=[_summarize(record) for record in records],
        )


def _result_title(item: TaskAttemptSummaryDTO) -> str:
    if item.task_label:
        return f"{item.unit_title}: {item.task_label}" if item.unit_title else item.task_label
    task_type = item.task_type.replace("_", " ").title() or "Unknown"
    return f"{task_type}: {item.task_ref_id or 'task'}"


def _result_detail(score: TaskAttemptScoreDTO) -> str:
    # Legacy detail formatting coerces null score fields to zero before building the label.
    band = score.band or 0.0
    band_label = (
        str(Decimal.from_float(band).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
        if abs(band) < 1e21
        else str(band)
    )
    if score.total_questions and score.total_questions > 0:
        correct = str(score.correct_count or 0).removesuffix(".0")
        total = str(score.total_questions).removesuffix(".0")
        return f"{correct}/{total} - band {band_label}"
    return f"Band {band_label}"


def _encode_result_component(value: str) -> str:
    return quote(value, safe="-_.!~*'()")


def _writing_analysis_id(record: dict[str, Any], task_type: str) -> str:
    refs = record.get("sourceRefs")
    payload = record.get("payload")
    refs = refs if isinstance(refs, dict) else {}
    payload = payload if isinstance(payload, dict) else {}
    source_key = (
        "writingTask1AnalysisId" if task_type == "writing_task1" else "writingTask2AnalysisId"
    )
    source_id = _text(refs.get(source_key))
    if source_id:
        return source_id
    analysis = payload.get("analysis")
    analysis_id = analysis.get("id") if isinstance(analysis, dict) else None
    submission = payload.get("submission")
    submission_id = (
        submission.get("analysisId")
        if task_type == "writing_task2" and isinstance(submission, dict)
        else None
    )
    return _text(analysis_id or submission_id or payload.get("analysisId"))


def result_task_mode(item: TaskAttemptSummaryDTO) -> str:
    if item.task_type in {"writing_task1", "writing_task2"}:
        return "writing"
    source_type = item.source_type
    if item.task_type == "reading":
        is_question = source_type in {"reading_passage", "reading_question_family"}
    else:
        is_question = (
            source_type in {"listening_block", "listening_question_family", "listening_part"}
            or "::part:" in item.task_ref_id
        )
    return "question" if is_question else "full"


def result_group_source(item: TaskAttemptSummaryDTO, mode: str) -> str:
    if mode == "writing":
        return item.task_type
    if mode == "full":
        return f"{item.task_type}_full"
    return item.source_type or ("reading_question_task" if item.task_type == "reading" else "task")


def _result_link(item: TaskAttemptSummaryDTO, record: dict[str, Any]) -> str:
    task_type = item.task_type
    if not task_type:
        return "/student/results"
    task_ref = _encode_result_component(item.task_ref_id)
    mode = result_task_mode(item)
    if mode == "writing":
        task_name = "writingTask1" if task_type == "writing_task1" else "writingTask2"
        analysis_id = _writing_analysis_id(record, task_type)
        link = f"/student/tests/{task_name}/result?set={task_ref}"
        return f"{link}&analysisId={_encode_result_component(analysis_id)}" if analysis_id else link

    attempt_number = str(max(1.0, item.attempt_number)).removesuffix(".0")
    source = _encode_result_component(result_group_source(item, mode))
    return f"/student/results/{task_type}/{mode}/{task_ref}/attempt-{attempt_number}?sourceType={source}"


class ListRecentCompletedTasksUseCase:
    def __init__(self, repository: StudentTaskAttemptRepository):
        self.repository = repository

    async def execute(
        self, student_id: str, *, limit: str | None, attempt_category: str | None
    ) -> RecentCompletedTasksDTO:
        filters = {"status": "completed"}
        category = recent_completed_category(attempt_category)
        if category:
            filters["attemptCategory"] = category
        records = await self.repository.list_page(
            student_id,
            filters,
            offset=0,
            limit=recent_completed_limit(limit),
            include_result_links=True,
        )
        items = []
        for record in records:
            item = _summarize(record)
            items.append(
                RecentCompletedTaskDTO(
                    **item.model_dump(),
                    title=_result_title(item),
                    detail=_result_detail(item.score),
                    to=_result_link(item, record),
                )
            )
        return RecentCompletedTasksDTO(count=len(items), items=items)
