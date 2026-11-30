from datetime import UTC, datetime
from typing import Any, Protocol

from app.modules.assignments.application.daily_curriculum import (
    DailyCurriculumModel,
    DailyCurriculumResponse,
    GetDailyCurriculum,
)
from app.modules.assignments.application.dtos import TaskAttemptSummaryDTO
from app.modules.assignments.application.task_attempts import TASK_TYPES, _summarize


class DailyCompletionRequest(DailyCurriculumModel):
    task_type: str | None = None
    task_ref_id: str | None = None
    task_label: str | None = None


class CompletedDailyTask(DailyCurriculumModel):
    task_type: str
    task_ref_id: str
    completed_at: str


class DailyCompletionResponse(DailyCurriculumResponse):
    message: str = "Daily task marked as completed."
    completed_task: CompletedDailyTask
    attempt: TaskAttemptSummaryDTO


class DailyCompletionError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code


class DailyCompletionWriter(Protocol):
    async def save_daily_completion(self, attempt: dict[str, Any]) -> dict[str, Any]: ...


class DailyProgressWriter(Protocol):
    async def save_daily_progress(
        self, student_id: str, email: str, progress: list[dict[str, Any]], attempt_count: int
    ) -> None: ...


class CompleteDailyTask:
    def __init__(
        self,
        curriculum: GetDailyCurriculum,
        attempts: DailyCompletionWriter,
        progress: DailyProgressWriter,
    ):
        self.curriculum = curriculum
        self.attempts = attempts
        self.progress = progress

    async def execute(
        self,
        request: DailyCompletionRequest,
        student_id: str,
        email: str,
        created_at: datetime | None,
    ) -> DailyCompletionResponse:
        email = email.strip().lower()
        if not student_id or not email:
            raise DailyCompletionError(401, "Student authorization is required.")
        task_type = (request.task_type or "").strip().lower()
        task_ref = (request.task_ref_id or "").strip()
        if task_type not in TASK_TYPES or not task_ref:
            raise DailyCompletionError(
                400,
                "`taskType` and `taskRefId` are required. taskType must be one of: "
                "reading, listening, writing_task1, writing_task2.",
            )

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
        if match is None:
            raise DailyCompletionError(
                404, f"Task '{task_type}:{task_ref}' is not present in published daily units."
            )
        unit, task = match
        if task.status == "locked":
            raise DailyCompletionError(403, unit.lock_hint or "This daily task is locked.")

        now = datetime.now(UTC)
        attempt = await self.attempts.save_daily_completion(
            {
                "studentUserId": student_id,
                "studentEmail": email,
                "attemptCategory": "daily",
                "sourceType": "daily_unit",
                "status": "completed",
                "unitId": unit.id,
                "unitTitle": unit.title,
                "unitOrder": unit.order,
                "unitTaskOrder": task.order,
                "unitTaskRef": task_key,
                "taskType": task_type,
                "taskRefId": task_ref,
                "taskLabel": (request.task_label or "").strip(),
                "submitReason": "manual",
                "forceReason": "",
                "isAutoSubmitted": False,
                "totalTimeSpentSeconds": 0,
                "score": {
                    "band": 0,
                    "percentage": None,
                    "correctCount": None,
                    "incorrectCount": None,
                    "totalQuestions": None,
                },
                "unitBreakdown": [],
                "payload": {"source": "legacy-complete-endpoint"},
                "sourceRefs": {},
                "submittedAt": now,
                "createdAt": now,
                "updatedAt": now,
                "__v": 0,
            }
        )
        refreshed = await self.curriculum.calculate(
            student_id, email, created_at, include_progress=True
        )
        await self.progress.save_daily_progress(
            student_id, email, refreshed.progress, refreshed.attempt_count
        )
        summary = _summarize(attempt)
        return DailyCompletionResponse(
            student_id=refreshed.response.student_id,
            units=refreshed.response.units,
            completed_task=CompletedDailyTask(
                task_type=task_type,
                task_ref_id=task_ref,
                completed_at=summary.submitted_at
                or now.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            ),
            attempt=summary,
        )
