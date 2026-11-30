import asyncio
import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from app.modules.assignments.application.dtos import DailyTaskUnitDTO
from app.modules.assignments.domain.entities import DailyTaskUnit
from app.modules.classrooms.public import (
    ClassroomNotFoundException,
    IClassroomService,
    UnauthorizedClassroomAccessException,
)
from app.modules.enrollment.public import EnrollmentService
from app.modules.identity.public import IdentityService, StudentContact
from app.modules.writing.public import LegacyWritingAnalysisService


class HomeworkResponseModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class HomeworkCompletionTotals(HomeworkResponseModel):
    completed_students: int
    total_students: int


class HomeworkUnitSummary(HomeworkResponseModel):
    unit_id: str
    title: str
    order: int
    status_summary: HomeworkCompletionTotals


class HomeworkCatalogUnit(HomeworkUnitSummary, DailyTaskUnitDTO):
    pass


class HomeworkClass(HomeworkResponseModel):
    id: str = Field(serialization_alias="_id")
    name: str
    teacher_id: str


class HomeworkAttemptScore(HomeworkResponseModel):
    attempt_number: float
    score: float | None
    submitted_at: str | None


class HomeworkSectionScores(HomeworkResponseModel):
    listening: float | None = None
    reading: float | None = None
    writing_task1: float | None = None
    writing_task2: float | None = None


class HomeworkRisk(HomeworkResponseModel):
    level: Literal["clean", "low", "medium", "high"]
    reasons: list[str]


class StudentHomeworkRow(HomeworkResponseModel):
    student_id: str
    student_name: str
    email: str
    status: Literal["complete", "incomplete"]
    completed_tasks: int
    total_tasks: int
    missing_tasks: list[str]
    attempts_count: float
    time_spent_seconds: float
    overall_score: float | None
    attempt_scores: list[HomeworkAttemptScore]
    section_scores: HomeworkSectionScores
    risk: HomeworkRisk


class ClassroomHomeworkResponse(HomeworkResponseModel):
    class_id: str
    selected_unit_id: str
    units: list[HomeworkUnitSummary]
    rows: list[StudentHomeworkRow]


class ClassroomHomeworkOverviewResponse(ClassroomHomeworkResponse):
    classroom: HomeworkClass = Field(serialization_alias="class")
    units: list[HomeworkCatalogUnit]


class PublishedHomeworkUnits(Protocol):
    async def list_published_curriculum(self) -> list[DailyTaskUnit]: ...


class HomeworkProgressReader(Protocol):
    async def list_homework_progress(
        self, student_ids: list[str], unit_ids: list[str]
    ) -> list[dict[str, Any]]: ...


class HomeworkAttemptReader(Protocol):
    async def list_homework_attempts(
        self, student_ids: list[str], unit_ids: list[str]
    ) -> list[dict[str, Any]]: ...


TaskKey = tuple[str, str]
AnalysisRef = tuple[str, str, str]
_TAB_FLAGS = {"tabswitchcount", "tabswitches", "blurcount", "focuslosscount"}
_AUTO_REASONS = {"auto", "focus-lost", "page-hide", "leave-page", "before-unload"}


def _task_key(task: dict[str, Any]) -> TaskKey:
    return str(task.get("taskType") or "").strip().lower(), str(task.get("taskRefId") or "").strip()


def _number(value: Any) -> float | None:
    try:
        result = (
            0.0 if value is None or (isinstance(value, str) and not value.strip()) else float(value)
        )
    except (TypeError, ValueError, OverflowError):
        return None
    return result if math.isfinite(result) else None


def _band(record: dict[str, Any], field: str) -> float | None:
    return _number(record[field]) if field in record else None


def _stored_date(value: Any) -> datetime | None:
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except ValueError:
            return None
    if isinstance(value, datetime):
        return value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)
    return None


def _iso_date(value: Any) -> str | None:
    date = _stored_date(value)
    return date.isoformat(timespec="milliseconds").replace("+00:00", "Z") if date else None


def _attempt_time(attempt: dict[str, Any]) -> float:
    date = _stored_date(attempt.get("submittedAt") or attempt.get("createdAt"))
    return date.timestamp() if date else 0.0


def _writing_references(attempts: list[dict[str, Any]], student_id: str) -> set[AnalysisRef]:
    references = set()
    for attempt in attempts:
        source_refs = attempt.get("sourceRefs") or {}
        for task, field in (
            ("writing_task1", "writingTask1AnalysisId"),
            ("writing_task2", "writingTask2AnalysisId"),
        ):
            analysis_id = str(source_refs.get(field) or "").strip()
            if analysis_id:
                references.add((task, analysis_id, student_id))
    return references


def _has_tab_switch(payload: Any) -> bool:
    pending = [payload]
    while pending:
        value = pending.pop()
        if isinstance(value, dict):
            for key, item in value.items():
                if key.lower() in _TAB_FLAGS and isinstance(item, (int, float)) and item > 0:
                    return True
            pending.extend(value.values())
        elif isinstance(value, list):
            pending.extend(value)
    return False


def _risk(attempts: list[dict[str, Any]], writing_flagged: bool) -> HomeworkRisk:
    reasons = []
    points = 0
    auto_count = sum(
        bool(item.get("isAutoSubmitted"))
        or str(item.get("submitReason") or "").lower() in _AUTO_REASONS
        for item in attempts
    )
    if auto_count:
        reasons.append(f"{auto_count} auto-submitted attempt(s) detected.")
        points += 3 if auto_count >= 2 else 2
    if any(_has_tab_switch(item.get("payload")) for item in attempts):
        reasons.append("Browser/tab switch activity detected.")
        points += 2
    if any(
        (_band(item.get("score") or {}, "band") or 0) >= 7
        and 0 < (_number(item.get("totalTimeSpentSeconds")) or 0) < 300
        for item in attempts
    ):
        reasons.append("High score submitted in unusually short time.")
        points += 2
    if any((_number(item.get("totalTimeSpentSeconds")) or 0) <= 0 for item in attempts):
        reasons.append("Missing or zero timing data in one or more attempts.")
        points += 1
    if writing_flagged:
        reasons.append("Writing analysis flagged possible off-topic/AI/plagiarism concerns.")
        points += 3
    level = "high" if points >= 6 else "medium" if points >= 3 else "low" if points else "clean"
    return HomeworkRisk(level=level, reasons=reasons)


@dataclass
class _StudentUnitActivity:
    student: StudentContact
    progress: dict[str, Any]
    attempts: list[dict[str, Any]]
    tasks: list[TaskKey]
    missing_count: int

    @property
    def complete(self) -> bool:
        return bool(self.tasks) and self.missing_count == 0

    @property
    def attempts_count(self) -> float:
        return _number(self.progress.get("attemptsCount")) or len(self.attempts)

    @property
    def active_or_eligible(self) -> bool:
        return bool(
            self.attempts_count > 0
            or len(self.tasks) > self.missing_count
            or self.progress.get("lastAttemptAt")
            or self.progress.get("calendarEligible")
            or self.progress.get("status") in {"available", "completed"}
        )

    def row(self, flagged: set[AnalysisRef]) -> StudentHomeworkRow:
        attempt_scores = []
        for attempt in self.progress.get("attempts") or []:
            number = _number(attempt.get("attemptNumber")) or 0
            if number > 0:
                attempt_scores.append(
                    HomeworkAttemptScore(
                        attempt_number=number,
                        score=_band(attempt, "band"),
                        submitted_at=_iso_date(attempt.get("submittedAt")),
                    )
                )
        attempt_scores.sort(key=lambda attempt: attempt.attempt_number)

        first_by_task = {}
        for attempt in sorted(self.attempts, key=_attempt_time):
            first_by_task.setdefault(_task_key(attempt), attempt)
        scores = {}
        for task in self.tasks:
            first = first_by_task.get(task)
            if first:
                band = _band(first.get("score") or {}, "band")
                if band is not None:
                    scores[task[0]] = band

        seconds = _number(self.progress.get("latestTimeSpentSeconds")) or 0
        if seconds <= 0:
            seconds = sum(_number(item.get("totalTimeSpentSeconds")) or 0 for item in self.attempts)

        return StudentHomeworkRow(
            student_id=self.student.id,
            student_name=self.student.full_name,
            email=self.student.email,
            status="complete" if self.complete else "incomplete",
            completed_tasks=len(self.tasks) - self.missing_count,
            total_tasks=len(self.tasks),
            # The legacy view uses a generic label when there is no completed attempt.
            missing_tasks=["Task"] * self.missing_count,
            attempts_count=self.attempts_count,
            time_spent_seconds=seconds,
            overall_score=attempt_scores[0].score
            if attempt_scores
            else _band(self.progress, "latestBand"),
            attempt_scores=attempt_scores,
            section_scores=HomeworkSectionScores(**scores),
            risk=_risk(
                self.attempts, bool(_writing_references(self.attempts, self.student.id) & flagged)
            ),
        )


def _default_unit(activities: dict[str, list[_StudentUnitActivity]]) -> str:
    last_completed = ""
    for unit_id, students in activities.items():
        if students and all(student.complete for student in students):
            last_completed = unit_id
        elif any(student.active_or_eligible for student in students):
            return unit_id
        else:
            return last_completed or unit_id
    return last_completed


class GetClassroomHomework:
    def __init__(
        self,
        classrooms: IClassroomService,
        enrollment: EnrollmentService,
        identity: IdentityService,
        units: PublishedHomeworkUnits,
        progress: HomeworkProgressReader,
        attempts: HomeworkAttemptReader,
        writing: LegacyWritingAnalysisService,
    ):
        self.classrooms = classrooms
        self.enrollment = enrollment
        self.identity = identity
        self.units = units
        self.progress = progress
        self.attempts = attempts
        self.writing = writing

    async def execute(
        self,
        class_id: str,
        teacher_id: str,
        teacher_organization: str | None,
        selected_unit_id: str | None = None,
    ) -> ClassroomHomeworkOverviewResponse | ClassroomHomeworkResponse:
        try:
            classroom = await self.classrooms.verify_teacher_access(class_id, teacher_id)
        except UnauthorizedClassroomAccessException:
            raise ClassroomNotFoundException() from None
        if (
            classroom.organization_id
            and teacher_organization
            and classroom.organization_id != teacher_organization
        ):
            raise ClassroomNotFoundException()

        units = await self.units.list_published_curriculum()
        students = []
        progress_docs, attempt_docs = [], []
        if units:
            ids = await self.enrollment.list_active_class_student_ids(
                classroom.id, teacher_id, allow_unassigned_teacher=True
            )
            students = await self.identity.list_classroom_students(
                ids, classroom.organization_id or teacher_organization
            )
        if students:
            ids = [student.id for student in students]
            unit_ids = [unit.id for unit in units]
            progress_docs, attempt_docs = await asyncio.gather(
                self.progress.list_homework_progress(ids, unit_ids),
                self.attempts.list_homework_attempts(ids, unit_ids),
            )

        progress_by_pair = {
            (str(doc["studentUserId"]), str(doc["unitId"])): doc for doc in progress_docs
        }
        attempts_by_pair = defaultdict(list)
        for doc in attempt_docs:
            attempts_by_pair[str(doc["studentUserId"]), str(doc["unitId"])].append(doc)

        activities = {}
        for unit in units:
            tasks = [_task_key(task) for task in unit.tasks]
            rows = []
            for student in students:
                pair = (student.id, unit.id)
                progress = progress_by_pair.get(pair, {})
                attempts = attempts_by_pair.get(pair, [])
                completed = {_task_key(ref) for ref in progress.get("completedTaskRefs") or []}
                completed.update(_task_key(attempt) for attempt in attempts)
                missing = sum(task not in completed for task in tasks)
                rows.append(_StudentUnitActivity(student, progress, attempts, tasks, missing))
            activities[unit.id] = rows

        selected = selected_unit_id if selected_unit_id in activities else _default_unit(activities)
        selected_rows = activities.get(selected, [])
        refs = {
            ref
            for row in selected_rows
            for ref in _writing_references(row.attempts, row.student.id)
        }
        flagged = await self.writing.find_flagged_classroom_analyses(
            refs, {student.id: student.email for student in students}
        )
        rows = [activity.row(flagged) for activity in selected_rows]
        summaries = [
            HomeworkUnitSummary(
                unit_id=unit.id,
                title=unit.title,
                order=unit.order,
                status_summary=HomeworkCompletionTotals(
                    completed_students=sum(row.complete for row in activities[unit.id]),
                    total_students=len(students),
                ),
            )
            for unit in units
        ]

        if selected_unit_id is not None:
            return ClassroomHomeworkResponse(
                class_id=classroom.id, selected_unit_id=selected, units=summaries, rows=rows
            )
        return ClassroomHomeworkOverviewResponse(
            class_id=classroom.id,
            selected_unit_id=selected,
            rows=rows,
            classroom=HomeworkClass(
                id=classroom.id, name=classroom.name, teacher_id=classroom.teacher_id
            ),
            units=[
                HomeworkCatalogUnit(
                    **summary.model_dump(), id=unit.id, status=unit.status, tasks=unit.tasks
                )
                for unit, summary in zip(units, summaries, strict=True)
            ],
        )
