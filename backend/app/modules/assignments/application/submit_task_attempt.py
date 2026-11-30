from datetime import UTC, datetime
from hashlib import sha256
from json import dumps
from typing import Any, Protocol

from pydantic import Field, JsonValue

from app.modules.assignments.application.additional_progression import AdditionalTaskProgression
from app.modules.assignments.application.daily_completion import (
    DailyCompletionError,
    DailyCompletionRequest,
    DailyProgressWriter,
)
from app.modules.assignments.application.daily_curriculum import (
    DailyCurriculumModel,
    DailyCurriculumUnit,
    GetDailyCurriculum,
    _half,
)
from app.modules.assignments.application.dtos import TaskAttemptSummaryDTO
from app.modules.assignments.application.task_attempts import (
    ATTEMPT_CATEGORIES,
    TASK_TYPES,
    _source_type,
    _submitted_at,
    _summarize,
)

_DEFAULT_SOURCES = {
    "reading": "reading_full",
    "listening": "listening_full",
    "writing_task1": "writing_task1_extra",
    "writing_task2": "writing_task2_extra",
}
_AUTO_REASONS = (
    "auto",
    "leave-page",
    "tab-hidden",
    "page-hide",
    "focus-lost",
    "audio-ended",
    "before-unload",
)


class AttemptInputScore(DailyCurriculumModel):
    band: float | None = Field(None, ge=0, le=9)
    percentage: float | None = Field(None, ge=0, le=100)
    correct_count: float | None = Field(None, ge=0, allow_inf_nan=False)
    incorrect_count: float | None = Field(None, ge=0, allow_inf_nan=False)
    total_questions: float | None = Field(None, ge=0, allow_inf_nan=False)


class AttemptSourceRefs(DailyCurriculumModel):
    reading_full_test_attempt_id: str = ""
    writing_task1_analysis_id: str = ""
    writing_task2_analysis_id: str = ""
    listening_block_attempt_ids: list[str] = Field(default_factory=list)


class AttemptUnitBreakdown(DailyCurriculumModel):
    task_type: str
    task_ref_id: str
    band: float | None = Field(None, ge=0, le=9)
    percentage: float | None = Field(None, ge=0, le=100)


class SubmitTaskAttemptRequest(DailyCompletionRequest):
    attempt_category: str | None = None
    source_type: str | None = None
    status: str | None = None
    submit_reason: str | None = None
    force_reason: str | None = None
    is_auto_submitted: bool = False
    submitted_at: str | None = None
    total_time_spent_seconds: float | None = Field(None, le=2**53 - 1, allow_inf_nan=False)
    score: AttemptInputScore | None = None
    source_refs: AttemptSourceRefs | None = None
    unit_breakdown: list[AttemptUnitBreakdown] | None = None
    payload: dict[str, JsonValue] | list[JsonValue] | None = None


class SubmitTaskAttemptResponse(DailyCurriculumModel):
    message: str = "Task attempt saved successfully."
    attempt: TaskAttemptSummaryDTO
    student_id: str | None = None
    units: list[DailyCurriculumUnit] | None = None


class TaskAttemptWriter(Protocol):
    async def find_attempt_request(self, student_id: str, key: str) -> dict[str, Any] | None: ...
    async def save_general_attempt(
        self, attempt: dict[str, Any], key: str | None, fingerprint: str
    ) -> dict[str, Any]: ...


class VerifiedWritingBand(Protocol):
    async def get_verified_task_band(
        self, task_type: str, task_ref: str, analysis_id: str, student_id: str, email: str
    ) -> float | None: ...


class SubmitTaskAttempt:
    def __init__(
        self,
        curriculum: GetDailyCurriculum,
        progression: AdditionalTaskProgression,
        attempts: TaskAttemptWriter,
        progress: DailyProgressWriter,
        writing: VerifiedWritingBand,
    ):
        self.curriculum = curriculum
        self.progression = progression
        self.attempts = attempts
        self.progress = progress
        self.writing = writing

    async def execute(
        self,
        request: SubmitTaskAttemptRequest,
        student_id: str,
        email: str,
        created_at: datetime | None,
        idempotency_key: str | None,
    ) -> SubmitTaskAttemptResponse:
        email = email.strip().lower()
        if not student_id or not email:
            raise DailyCompletionError(401, "Student authorization is required.")
        task_type = (request.task_type or "").strip().lower()
        task_ref = (request.task_ref_id or "").strip()
        if task_type not in TASK_TYPES or not task_ref:
            raise DailyCompletionError(
                400,
                "`taskType` and `taskRefId` are required. taskType must be one of: reading, listening, writing_task1, writing_task2.",
            )

        category = (request.attempt_category or "").strip().lower()
        source = _source_type(request.source_type)
        client_date = _submitted_at(request.submitted_at)
        header = (idempotency_key or "").strip()
        key = f"header:{header}" if header else None
        if not key and client_date:
            key = "event:" + dumps([task_type, task_ref, category, source, client_date])
        try:
            content = dumps(request.model_dump(mode="json"), sort_keys=True, allow_nan=False)
        except ValueError as exc:
            raise DailyCompletionError(
                400, "Task attempt data must contain finite JSON values."
            ) from exc
        fingerprint = sha256(content.encode()).hexdigest()
        existing = await self.attempts.find_attempt_request(student_id, key) if key else None
        if existing:
            return await self._response(existing, student_id, email, created_at, fingerprint)

        curriculum = await self.curriculum.execute(student_id, email, created_at, None)
        task_key = f"{task_type}::{task_ref}"
        match = next(
            (
                (unit, task)
                for unit in curriculum.units
                for task in unit.tasks
                if task.task_id == task_key
            ),
            None,
        )
        if category not in ATTEMPT_CATEGORIES:
            category = "daily" if match else "additional"
        if category == "daily":
            if not match:
                raise DailyCompletionError(
                    404, f"Task '{task_type}:{task_ref}' is not present in published daily units."
                )
            unit, task = match
            if task.status == "locked":
                raise DailyCompletionError(403, unit.lock_hint or "This daily task is locked.")
            source = source or "daily_unit"
        else:
            source = source or _DEFAULT_SOURCES[task_type]
            await self.progression.require_unlocked(
                student_id, task_type, task_ref, source, request.payload
            )

        input_score = request.score or AttemptInputScore()
        score = input_score.model_dump(by_alias=True)
        score["band"] = _half(input_score.band or 0)
        for field in ("percentage", "correctCount", "incorrectCount", "totalQuestions"):
            score[field] = score[field] or 0
        refs = (request.source_refs or AttemptSourceRefs()).model_dump(by_alias=True)
        if task_type in {"writing_task1", "writing_task2"}:
            field = (
                "writingTask1AnalysisId"
                if task_type == "writing_task1"
                else "writingTask2AnalysisId"
            )
            reference = refs[field].strip()
            verified = (
                await self.writing.get_verified_task_band(
                    task_type, task_ref, reference, student_id, email
                )
                if reference
                else None
            )
            score["band"] = _half(verified) if verified is not None else None
            refs[field] = reference if verified is not None else ""

        now = datetime.now(UTC)
        submit_reason = (request.submit_reason or "").strip() or "manual"
        force_reason = (request.force_reason or "").strip()
        reasons = f"{submit_reason} {force_reason}".lower()
        attempt = {
            "studentUserId": student_id,
            "studentEmail": email,
            "attemptCategory": category,
            "sourceType": source,
            "status": (request.status or "").strip() or "completed",
            "taskType": task_type,
            "taskRefId": task_ref,
            "taskLabel": (request.task_label or "").strip(),
            "submitReason": submit_reason,
            "forceReason": force_reason,
            "isAutoSubmitted": request.is_auto_submitted
            or any(reason in reasons for reason in _AUTO_REASONS),
            "totalTimeSpentSeconds": int(max(0, request.total_time_spent_seconds or 0) + 0.5),
            "score": score,
            "unitBreakdown": [
                item.model_dump(by_alias=True) for item in (request.unit_breakdown or [])
            ],
            "sourceRefs": refs,
            "payload": request.payload if request.payload is not None else {},
            "unitId": match[0].id if match else "",
            "unitTitle": match[0].title if match else "",
            "unitOrder": match[0].order if match else 0,
            "unitTaskOrder": match[1].order if match else None,
            "unitTaskRef": task_key if match else "",
            "submittedAt": now,
            "createdAt": now,
            "updatedAt": now,
            "__v": 0,
        }
        saved = await self.attempts.save_general_attempt(attempt, key, fingerprint)
        return await self._response(saved, student_id, email, created_at, fingerprint)

    async def _response(
        self,
        attempt: dict[str, Any],
        student_id: str,
        email: str,
        created_at: datetime | None,
        fingerprint: str,
    ) -> SubmitTaskAttemptResponse:
        if attempt.get("requestFingerprint", fingerprint) != fingerprint:
            raise DailyCompletionError(
                409, "This idempotency key was already used for a different task attempt."
            )
        summary = _summarize(attempt)
        if summary.attempt_category != "daily":
            return SubmitTaskAttemptResponse(
                message="Task attempt saved successfully.", attempt=summary
            )
        refreshed = await self.curriculum.calculate(
            student_id, email, created_at, include_progress=True
        )
        await self.progress.save_daily_progress(
            student_id, email, refreshed.progress, refreshed.attempt_count
        )
        return SubmitTaskAttemptResponse(
            message="Task attempt saved successfully.",
            attempt=summary,
            student_id=refreshed.response.student_id,
            units=refreshed.response.units,
        )
