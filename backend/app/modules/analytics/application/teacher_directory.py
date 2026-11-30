import asyncio
import math
import re
import unicodedata
from collections import Counter
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from app.modules.analytics.application.student_weaknesses import (
    FALLBACK_LABEL,
    top_student_weaknesses,
)
from app.modules.assignments.public import StudentPerformanceService
from app.modules.enrollment.public import TeacherRoster
from app.modules.identity.public import StudentContact
from app.modules.writing.public import LegacyWritingAnalysisService


class DirectoryModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class DirectoryClass(DirectoryModel):
    class_id: str
    name: str


class DirectoryMetrics(DirectoryModel):
    scored_attempts_count: int
    unit_attempts_count: int
    total_time_spent_seconds: float


class DirectoryStudent(DirectoryModel):
    student_id: str
    full_name: str
    email: str
    classes: list[DirectoryClass]
    average_score: float | None
    weakest_area: str
    weakest_area_count: float
    status: Literal["active", "no recent activity"]
    last_activity_at: str | None
    attempts_count: int
    completed_units_count: int
    summary_metrics: DirectoryMetrics


class DirectoryScore(DirectoryModel):
    value: float | None
    student_count: int


class DirectoryWeakness(DirectoryModel):
    label: str
    count: int


class DirectorySummary(DirectoryModel):
    total_students: int
    most_common_weakness: DirectoryWeakness
    status_count: dict[str, int]
    lowest_score: DirectoryScore
    average_score: float | None
    highest_score: DirectoryScore


class DirectoryPagination(DirectoryModel):
    page: int
    limit: int
    total: int
    total_pages: int


class TeacherDirectoryResponse(DirectoryModel):
    summary: DirectorySummary
    students: list[DirectoryStudent]
    pagination: DirectoryPagination


class TeacherDirectoryQuery(DirectoryModel):
    search: str | None = None
    class_id: str | None = None
    sort_by: str | None = None
    sort_direction: str | None = None
    page: str | None = None
    limit: str | None = None


def _positive_int(value: str | None, default: int, maximum: int) -> int:
    match = re.match(r"^\s*\+?([0-9]+)", value or "")
    if not match or not (number := match[1].lstrip("0")):
        return default
    return maximum if len(number) > len(str(maximum)) else min(int(number), maximum)


def _normalized(value: str | None, length: int) -> str:
    return " ".join((value or "").split())[:length]


def _natural_key(value: str) -> tuple[tuple[bool, int | str], ...]:
    normalized = "".join(
        char
        for char in unicodedata.normalize("NFKD", value.casefold())
        if not unicodedata.combining(char)
    )
    return tuple(
        (part.isdecimal(), int(part) if part.isdecimal() else part)
        for part in re.split(r"([0-9]+)", normalized)
    )


def _round_score(value: float) -> float:
    return math.floor(value * 10 + 0.5) / 10


def _activity_date(values: tuple[Any, ...]) -> datetime | None:
    dates = []
    for value in values:
        if isinstance(value, str):
            try:
                value = datetime.fromisoformat(value)
            except ValueError:
                continue
        if isinstance(value, datetime):
            dates.append(value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC))
    return max(dates, default=None)


def _student_row(
    student: StudentContact,
    classes: list[DirectoryClass],
    attempts: dict[str, Any],
    units: dict[str, Any],
    weakness: tuple[str, float],
    now: datetime,
) -> DirectoryStudent:
    activity_at = _activity_date(
        (
            attempts.get("lastAttemptAt"),
            units.get("lastUnitActivityAt"),
            units.get("lastCompletedAt"),
        )
    )
    score = float(str(attempts.get("averageScore") or 0))
    average = _round_score(score) if math.isfinite(score) else None
    return DirectoryStudent(
        student_id=student.id,
        full_name=student.full_name,
        email=student.email,
        classes=classes,
        average_score=average,
        weakest_area=weakness[0],
        weakest_area_count=weakness[1],
        status="active"
        if activity_at and activity_at >= now - timedelta(days=14)
        else "no recent activity",
        last_activity_at=activity_at.isoformat(timespec="milliseconds").replace("+00:00", "Z")
        if activity_at
        else None,
        attempts_count=attempts.get("attemptsCount", 0),
        completed_units_count=units.get("completedUnitsCount", 0),
        summary_metrics=DirectoryMetrics(
            scored_attempts_count=attempts.get("scoredAttemptsCount", 0),
            unit_attempts_count=units.get("unitAttemptsCount", 0),
            total_time_spent_seconds=attempts.get("totalTimeSpentSeconds", 0),
        ),
    )


def _summary(rows: list[DirectoryStudent]) -> DirectorySummary:
    scores = [row.average_score or 0 for row in rows]
    low, high = min(scores, default=None), max(scores, default=None)
    weaknesses = Counter(row.weakest_area for row in rows if row.weakest_area != FALLBACK_LABEL)
    label, count = min(
        weaknesses.items(),
        key=lambda item: (-item[1], _natural_key(item[0])),
        default=(FALLBACK_LABEL, 0),
    )
    return DirectorySummary(
        total_students=len(rows),
        most_common_weakness=DirectoryWeakness(label=label, count=count),
        status_count=dict(Counter(row.status.replace(" ", "") for row in rows)),
        lowest_score=DirectoryScore(value=low, student_count=scores.count(low)),
        average_score=_round_score(sum(scores) / len(scores)) if scores else None,
        highest_score=DirectoryScore(value=high, student_count=scores.count(high)),
    )


def _page(rows: list[DirectoryStudent], query: TeacherDirectoryQuery) -> TeacherDirectoryResponse:
    sort_by = _normalized(query.sort_by, 40)
    sort_direction = (query.sort_direction or "").lower() == "desc"
    search = _normalized(query.search, 120).lower()
    page = _positive_int(query.page, 1, 10000)
    limit = _positive_int(query.limit, 25, 100)
    filtered = [
        row
        for row in rows
        if not search
        or search
        in " ".join(
            (
                row.full_name,
                row.email,
                row.weakest_area,
                row.status,
                " ".join(cls.name for cls in row.classes),
            )
        ).lower()
    ]
    if sort_by == "score":
        filtered.sort(key=lambda row: row.average_score or 0, reverse=sort_direction)
    elif sort_by == "attemptsCount":
        filtered.sort(key=lambda row: row.attempts_count, reverse=sort_direction)
    else:

        def value(row: DirectoryStudent) -> str:
            return {
                "class": row.classes[0].name if row.classes else "",
                "weakestArea": row.weakest_area,
                "status": row.status,
                "lastActivityAt": row.last_activity_at or "",
            }.get(sort_by, row.full_name or row.email)

        filtered.sort(key=lambda row: _natural_key(value(row)), reverse=sort_direction)

    total = len(filtered)
    total_pages = (total + limit - 1) // limit
    page = min(page, total_pages) if total_pages else page
    start = (page - 1) * limit
    return TeacherDirectoryResponse(
        summary=_summary(rows),
        students=filtered[start : start + limit],
        pagination=DirectoryPagination(
            page=page, limit=limit, total=total, total_pages=total_pages
        ),
    )


class GetTeacherStudentDirectory:
    def __init__(
        self,
        roster: TeacherRoster,
        performance: StudentPerformanceService,
        writing: LegacyWritingAnalysisService,
    ):
        self.roster = roster
        self.performance = performance
        self.writing = writing

    async def execute(
        self, teacher_id: str, organization_id: str | None, query: TeacherDirectoryQuery
    ) -> TeacherDirectoryResponse:
        students = await self.roster.list_students(
            teacher_id, organization_id, class_id=_normalized(query.class_id, 80)
        )
        if not students:
            return _page([], query)

        performance, writing = await asyncio.gather(
            self.performance.get_student_directory_performance(list(students)),
            self.writing.list_directory_weakness_inputs(list(students)),
        )
        weaknesses = top_student_weaknesses(performance.weakness_attempts, writing)
        now = datetime.now(UTC)
        rows = [
            _student_row(
                student.contact,
                [DirectoryClass(class_id=room.id, name=room.name) for room in student.classrooms],
                performance.attempts.get(student_id, {}),
                performance.units.get(student_id, {}),
                weaknesses.get(student_id, (FALLBACK_LABEL, 0)),
                now,
            )
            for student_id, student in students.items()
        ]
        return _page(rows, query)
