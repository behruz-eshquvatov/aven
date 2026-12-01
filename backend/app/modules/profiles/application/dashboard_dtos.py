from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class StudentDashboardStatsDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    study_streak_days: int = Field(0, alias="studyStreakDays")
    total_minutes_studied: int = Field(0, alias="totalMinutesStudied")
    band_score: float = Field(0.0, alias="bandScore")
    tests_completed: int = Field(0, alias="testsCompleted")


class ActiveClassroomDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    name: str
    teacher_name: str = Field("Instructor", alias="teacherName")


class RecentAttemptSummaryDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    test_id: str = Field(..., alias="testId")
    test_title: str = Field("", alias="testTitle")
    section: str = "listening"
    score: int = 0
    total_questions: int = Field(0, alias="totalQuestions")
    band: float | None = None
    percentage: int = 0
    completed_at: str | None = Field(None, alias="completedAt")
    title: str = ""
    detail: str = ""
    to: str = ""


class RecentAttemptsWrapperDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    count: int = 0
    items: list[RecentAttemptSummaryDTO] = Field(default_factory=list)


class DailyTasksUnitDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="allow")

    unit_id: str = Field(..., alias="unitId")
    unit_number: int = Field(1, alias="unitNumber")
    title: str = ""
    tasks: list[dict[str, Any]] = Field(default_factory=list)
    completed: bool = False


class DailyTasksWrapperDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    units: list[DailyTasksUnitDTO] = Field(default_factory=list)


class StudentDashboardDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    stats: StudentDashboardStatsDTO
    active_class: ActiveClassroomDTO | None = Field(None, alias="activeClass")
    today_tasks: list[dict[str, Any]] = Field(default_factory=list, alias="todayTasks")
    recent_attempts: RecentAttemptsWrapperDTO = Field(
        default_factory=RecentAttemptsWrapperDTO, alias="recentAttempts"
    )
    profile: dict[str, Any] = Field(default_factory=dict)
    daily_tasks: DailyTasksWrapperDTO = Field(
        default_factory=DailyTasksWrapperDTO, alias="dailyTasks"
    )
    heatmap: dict[str, Any] = Field(default_factory=dict)
    analytics_summary: dict[str, Any] | None = Field(None, alias="analyticsSummary")
    fetched_at: str = Field(..., alias="fetchedAt")
