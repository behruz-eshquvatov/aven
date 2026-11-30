from datetime import UTC, datetime
from typing import Annotated, Protocol

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer
from pydantic.alias_generators import to_camel

from app.modules.enrollment.public import TeacherClassStudentAccess


def _format_utc(value: datetime) -> str:
    value = value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)
    return value.isoformat(timespec="milliseconds").replace("+00:00", "Z")


ProgressDate = Annotated[datetime, PlainSerializer(_format_utc, return_type=str, when_used="json")]


class ProgressResponseModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class CompletedTaskRef(ProgressResponseModel):
    task_type: str | None = None
    task_ref_id: str | None = None
    latest_attempt_id: str | None = None
    completed_at: ProgressDate | None = None


class UnitAttempt(ProgressResponseModel):
    attempt_number: int | None = None
    submitted_at: ProgressDate | None = None
    band: float | None = None
    score_percent: float | None = None
    total_time_spent_seconds: int | None = None
    breakdown_label: str | None = None
    task_attempt_ids: list[str] | None = None


class StudentUnitProgress(ProgressResponseModel):
    id: str = Field(alias="_id")
    student_user_id: str
    student_email: str | None = None
    unit_id: str | None = None
    unit_title: str | None = None
    unit_order: int | None = None
    calendar_day_index: int | None = None
    calendar_eligible: bool | None = None
    calendar_available_at: ProgressDate | None = None
    status: str | None = None
    latest_band: float | None = None
    latest_score_percent: float | None = None
    latest_time_spent_seconds: int | None = None
    attempts_count: int | None = None
    completed_task_refs: list[CompletedTaskRef] | None = None
    attempts: list[UnitAttempt] | None = None
    completed_at: ProgressDate | None = None
    last_attempt_at: ProgressDate | None = None
    created_at: ProgressDate | None = None
    updated_at: ProgressDate | None = None
    version: int | None = Field(default=None, alias="__v")


class TeacherStudentProgressResponse(ProgressResponseModel):
    student_id: str
    count: int
    units: list[StudentUnitProgress]


class StudentUnitProgressReader(Protocol):
    async def list_for_student(self, student_id: str) -> list[StudentUnitProgress]: ...


class GetTeacherStudentProgress:
    def __init__(
        self,
        access: TeacherClassStudentAccess,
        progress: StudentUnitProgressReader,
    ):
        self.access = access
        self.progress = progress

    async def execute(
        self, class_id: str, student_id: str, teacher_id: str, teacher_organization: str | None
    ) -> TeacherStudentProgressResponse:
        await self.access.require_active_student(
            class_id, student_id, teacher_id, teacher_organization
        )
        units = await self.progress.list_for_student(student_id)
        return TeacherStudentProgressResponse(student_id=student_id, count=len(units), units=units)
