import asyncio
import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Literal, Protocol
from urllib.parse import quote

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from app.modules.assignments.application.task_attempts import _positive_int, _submitted_at
from app.modules.assignments.domain.entities import DailyTaskUnit

UnitStatus = Literal["locked", "completed", "available"]
TaskKey = tuple[str, str]
_TASK_INFO = {
    "reading": ("Reading", "reading/full", "R"),
    "listening": ("Listening", "listening/full", "L"),
    "writing_task1": ("Writing Task 1", "writingTask1", "W1"),
    "writing_task2": ("Writing Task 2", "writingTask2", "W2"),
}
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


class DailyCurriculumModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class DailyCurriculumTask(DailyCurriculumModel):
    id: str
    task_id: str
    task_type: str
    task_ref_id: str
    order: int
    label: str
    to: str
    status: Literal["locked", "completed", "pending"]


class DailyCurriculumScore(DailyCurriculumModel):
    attempt_number: int
    date: str
    band: float
    score_percent: float
    time_spent_seconds: int
    time_label: str
    breakdown: str
    task_attempt_ids: list[str] = Field(default_factory=list, exclude=True)
    raw_band: float | None = Field(default=None, exclude=True)
    raw_score_percent: float | None = Field(default=None, exclude=True)


class DailyCurriculumAttempt(DailyCurriculumScore):
    id: str
    label: str


class DailyCurriculumUnit(DailyCurriculumModel):
    id: str
    unit_id: str
    unit: str
    title: str
    order: int
    status: Literal["today", "locked", "completed"]
    status_raw: UnitStatus
    tasks_count: int
    completed_tasks_count: int
    latest_band: float
    latest_score_percent: float
    latest_time_spent_seconds: int
    latest_time_spent_label: str
    attempts_count: int
    completed_at: str | None
    calendar_day_index: int
    calendar_eligible: bool
    calendar_available_at: str
    lock_hint: str
    attempts: list[DailyCurriculumAttempt]
    latest_attempt: DailyCurriculumScore | None
    tasks: list[DailyCurriculumTask]


class DailyCurriculumResponse(DailyCurriculumModel):
    student_id: str
    units: list[DailyCurriculumUnit]


@dataclass(frozen=True)
class DailyCurriculumCalculation:
    response: DailyCurriculumResponse
    progress: list[dict[str, Any]]
    attempt_count: int


class PublishedCurriculum(Protocol):
    async def list_published_curriculum(self) -> list[DailyTaskUnit]: ...


class CompletedDailyAttempts(Protocol):
    async def list_completed_daily_attempts(self, student_id: str) -> list[dict[str, Any]]: ...


class ExaminationTitles(Protocol):
    async def get_result_metadata(self, kind: str, ids: set[str]) -> dict[str, dict[str, Any]]: ...


class WritingTopics(Protocol):
    async def get_result_topics(self, ids: set[str], *, task_number: int) -> dict[str, str]: ...


@dataclass(frozen=True)
class _CurriculumUnit:
    id: str
    title: str
    order: int
    keys: list[TaskKey]


def _task_key(record: dict[str, Any]) -> TaskKey:
    return str(record.get("taskType") or "").strip().lower(), str(
        record.get("taskRefId") or ""
    ).strip()


def _ordered_keys(unit: DailyTaskUnit) -> list[TaskKey]:
    ordered = [
        (_positive_int(task.get("order"), index), _task_key(task))
        for index, task in enumerate(unit.tasks or [], 1)
        if isinstance(task, dict)
    ]
    ordered.sort(key=lambda task: task[0])
    return [key for _, key in ordered if key[0] in _TASK_INFO and key[1]]


def _number(value: Any) -> float | None:
    try:
        number = float(
            0 if value is None or (isinstance(value, str) and not value.strip()) else value
        )
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _score(attempt: dict[str, Any], key: str) -> float | None:
    values = attempt.get("score")
    return _number(values[key]) if isinstance(values, dict) and key in values else None


def _half(value: float) -> float:
    return math.floor(value * 2 + 0.5) / 2


def _band(attempt: dict[str, Any], percentage: float | None) -> float | None:
    band = _score(attempt, "band")
    if band is not None:
        return _half(max(0, min(band, 9)))
    return _half(max(0, min(percentage, 100)) / 100 * 9) if percentage is not None else None


def _duration(seconds: int) -> str:
    hours, minutes = divmod(seconds // 60, 60)
    return f"{hours}h {minutes}m" if hours else f"{minutes}m"


def _snapshot(
    attempts: list[tuple[TaskKey, dict[str, Any]]], number: int, date: str
) -> DailyCurriculumScore:
    bands, percentages, breakdown = [], [], []
    for (task_type, _), attempt in attempts:
        percentage = _score(attempt, "percentage")
        band = _band(attempt, percentage)
        abbreviation = _TASK_INFO[task_type][2]
        if band is not None:
            bands.append(band)
            abbreviation += f" {band:.1f}"
        if percentage is not None:
            percentages.append(percentage)
        breakdown.append(abbreviation)
    seconds = math.floor(
        sum(max(0, _number(item.get("totalTimeSpentSeconds")) or 0) for _, item in attempts) + 0.5
    )
    band = _half(sum(bands) / len(bands)) if bands else None
    percentage = (
        float(
            Decimal.from_float(sum(percentages) / len(percentages)).quantize(
                Decimal("0.1"), rounding=ROUND_HALF_UP
            )
        )
        if percentages
        else None
    )
    return DailyCurriculumScore(
        attempt_number=number,
        date=date,
        band=band or 0,
        score_percent=percentage or 0,
        time_spent_seconds=seconds,
        time_label=_duration(seconds),
        breakdown=" / ".join(breakdown),
        task_attempt_ids=[str(item["_id"]) for _, item in attempts],
        raw_band=band,
        raw_score_percent=percentage,
    )


def _unit_history(
    keys: list[TaskKey], history: dict[TaskKey, list[tuple[int, dict[str, Any]]]], now: str
) -> list[DailyCurriculumScore]:
    latest = {}
    snapshots = []
    unique_keys = dict.fromkeys(keys)
    events = [
        (index, key, attempt) for key in unique_keys for index, attempt in history.get(key, [])
    ]
    for _, key, attempt in sorted(events, key=lambda event: event[0]):
        latest[key] = attempt
        if len(latest) == len(unique_keys):
            date = _submitted_at(attempt.get("submittedAt") or attempt.get("createdAt")) or now
            snapshots.append(
                _snapshot([(task, latest[task]) for task in keys], len(snapshots) + 1, date)
            )
    return snapshots


def _task_view(
    key: TaskKey, name: str, index: int, status: UnitStatus, completed: bool
) -> DailyCurriculumTask:
    task_type, ref = key
    label, path, _ = _TASK_INFO[task_type]
    task_id = f"{task_type}::{ref}"
    encoded = quote(ref, safe="~!*'()")
    return DailyCurriculumTask(
        id=task_id,
        task_id=task_id,
        task_type=task_type,
        task_ref_id=ref,
        order=index,
        label=f"{label}: {name.strip() or ref}",
        to=f"/student/tests/{path}/{encoded}?mode=daily",
        status="locked" if status == "locked" else "completed" if completed else "pending",
    )


def _progress_document(
    unit: DailyCurriculumUnit,
    latest_attempts: dict[TaskKey, dict[str, Any]],
    snapshots: list[DailyCurriculumScore],
) -> dict[str, Any]:
    attempts = [
        {
            "attemptNumber": snapshot.attempt_number,
            "submittedAt": datetime.fromisoformat(snapshot.date),
            "band": snapshot.raw_band,
            "scorePercent": snapshot.raw_score_percent,
            "totalTimeSpentSeconds": snapshot.time_spent_seconds,
            "breakdownLabel": snapshot.breakdown,
            "taskAttemptIds": snapshot.task_attempt_ids,
        }
        for snapshot in snapshots
    ]
    completed_refs = []
    for task_type, ref in latest_attempts:
        attempt = latest_attempts[task_type, ref]
        completed_at = _submitted_at(attempt.get("submittedAt") or attempt.get("createdAt"))
        completed_refs.append(
            {
                "taskType": task_type,
                "taskRefId": ref,
                "latestAttemptId": str(attempt["_id"]),
                "completedAt": datetime.fromisoformat(completed_at) if completed_at else None,
            }
        )
    return {
        "unitId": unit.unit_id,
        "unitTitle": unit.title,
        "unitOrder": unit.order,
        "calendarDayIndex": unit.calendar_day_index,
        "calendarEligible": unit.calendar_eligible,
        "calendarAvailableAt": datetime.fromisoformat(unit.calendar_available_at),
        "status": unit.status_raw,
        "latestBand": snapshots[-1].raw_band if attempts else None,
        "latestScorePercent": snapshots[-1].raw_score_percent if attempts else None,
        "latestTimeSpentSeconds": unit.latest_time_spent_seconds,
        "attemptsCount": len(attempts),
        "completedTaskRefs": completed_refs,
        "attempts": attempts,
        "completedAt": attempts[0]["submittedAt"] if attempts else None,
        "lastAttemptAt": attempts[-1]["submittedAt"] if attempts else None,
    }


class GetDailyCurriculum:
    def __init__(
        self,
        units: PublishedCurriculum,
        attempts: CompletedDailyAttempts,
        examinations: ExaminationTitles,
        writing: WritingTopics,
    ):
        self.units = units
        self.attempts = attempts
        self.examinations = examinations
        self.writing = writing

    async def execute(
        self,
        student_id: str,
        email: str,
        created_at: datetime | None,
        status_filter: str | None,
    ) -> DailyCurriculumResponse:
        calculation = await self.calculate(
            student_id, email, created_at, status_filter=status_filter
        )
        return calculation.response

    async def calculate(
        self,
        student_id: str,
        email: str,
        created_at: datetime | None,
        *,
        status_filter: str | None = None,
        include_progress: bool = False,
    ) -> DailyCurriculumCalculation:
        curriculum = []
        for index, unit in enumerate(await self.units.list_published_curriculum(), 1):
            keys = _ordered_keys(unit)
            if unit.id and keys:
                curriculum.append(
                    _CurriculumUnit(
                        id=unit.id,
                        title=unit.title.strip() or f"Unit {index}",
                        order=_positive_int(str(unit.order), index),
                        keys=keys,
                    )
                )
        curriculum.sort(key=lambda unit: unit.order)
        email = email.strip().lower()
        if not curriculum:
            return DailyCurriculumCalculation(
                DailyCurriculumResponse(student_id=email, units=[]), [], 0
            )

        task_refs = defaultdict(set)
        for unit in curriculum:
            for task_type, ref in unit.keys:
                task_refs[task_type].add(ref)
        attempts, reading, listening, task1, task2 = await asyncio.gather(
            self.attempts.list_completed_daily_attempts(student_id),
            self.examinations.get_result_metadata("reading_test", task_refs["reading"]),
            self.examinations.get_result_metadata("listening_test", task_refs["listening"]),
            self.writing.get_result_topics(task_refs["writing_task1"], task_number=1),
            self.writing.get_result_topics(task_refs["writing_task2"], task_number=2),
        )
        titles = {
            "reading": {key: str(value.get("title") or "") for key, value in reading.items()},
            "listening": {key: str(value.get("title") or "") for key, value in listening.items()},
            "writing_task1": task1,
            "writing_task2": task2,
        }
        history = defaultdict(list)
        for index, attempt in enumerate(attempts):
            key = _task_key(attempt)
            if key[1] in task_refs.get(key[0], ()):
                history[key].append((index, attempt))

        now = datetime.now(UTC)
        anchor = created_at or now
        anchor = anchor.replace(tzinfo=UTC) if anchor.tzinfo is None else anchor.astimezone(UTC)
        anchor = anchor.replace(hour=0, minute=0, second=0, microsecond=0)
        eligible_units = max(0, (now.date() - anchor.date()).days) + 1
        now_iso = _submitted_at(now) or ""
        previous_completed = True
        units = []
        progress = []
        for index, unit in enumerate(curriculum, 1):
            snapshots = _unit_history(unit.keys, history, now_iso)
            latest = snapshots[-1] if snapshots else None
            eligible = index <= eligible_units
            status: UnitStatus = (
                "completed"
                if latest
                else "available"
                if eligible and previous_completed
                else "locked"
            )
            previous_completed = previous_completed and status == "completed"
            calendar_date = anchor + timedelta(days=index - 1)
            tasks = []
            previous_task_completed = True
            for position, key in enumerate(unit.keys, 1):
                task_done = key in history
                task_status: UnitStatus = (
                    "locked"
                    if status == "locked" or (not task_done and not previous_task_completed)
                    else status
                )
                tasks.append(
                    _task_view(
                        key,
                        titles[key[0]].get(key[1], ""),
                        position,
                        task_status,
                        task_done,
                    )
                )
                previous_task_completed = previous_task_completed and task_done
            lock_hint = ""
            if status == "locked":
                lock_hint = (
                    f"Scheduled for {_MONTHS[calendar_date.month - 1]} {calendar_date.day}, {calendar_date.year}"
                    if not eligible
                    else f"Complete {curriculum[index - 2].title} to unlock"
                )
            seconds = latest.time_spent_seconds if latest else 0
            units.append(
                DailyCurriculumUnit(
                    id=unit.id,
                    unit_id=unit.id,
                    unit=unit.title,
                    title=unit.title,
                    order=unit.order,
                    status="today" if status == "available" else status,
                    status_raw=status,
                    tasks_count=len(tasks),
                    completed_tasks_count=sum(task.status == "completed" for task in tasks),
                    latest_band=latest.band if latest else 0,
                    latest_score_percent=latest.score_percent if latest else 0,
                    latest_time_spent_seconds=seconds,
                    latest_time_spent_label=_duration(seconds),
                    attempts_count=len(snapshots),
                    completed_at=snapshots[0].date if snapshots else None,
                    calendar_day_index=index,
                    calendar_eligible=eligible,
                    calendar_available_at=_submitted_at(calendar_date) or "",
                    lock_hint=lock_hint,
                    latest_attempt=latest,
                    tasks=tasks,
                    attempts=[
                        DailyCurriculumAttempt(
                            **snapshot.model_dump(),
                            id=f"{unit.id}:attempt:{snapshot.attempt_number}",
                            label=f"Attempt {snapshot.attempt_number}",
                        )
                        for snapshot in snapshots
                    ],
                )
            )
            if include_progress:
                latest_attempts = {key: history[key][-1][1] for key in unit.keys if key in history}
                progress.append(_progress_document(units[-1], latest_attempts, snapshots))
        normalized_status = (status_filter or "").strip().lower()
        if normalized_status:
            units = [unit for unit in units if unit.status == normalized_status]
        return DailyCurriculumCalculation(
            DailyCurriculumResponse(student_id=email, units=units), progress, len(attempts)
        )
