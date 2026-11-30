from datetime import UTC, datetime
from typing import Annotated, Protocol

from pydantic import BaseModel, ConfigDict, Field, JsonValue, PlainSerializer
from pydantic.alias_generators import to_camel

from app.core.exceptions import PermissionDeniedException
from app.modules.enrollment.public import TeacherClassStudentAccess
from app.modules.identity.public import IdentityService
from app.modules.study_activity.public import build_yearly_heatmap, normalize_heatmap_entries


def _format_date(value: datetime) -> str:
    utc = value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)
    return utc.isoformat(timespec="milliseconds").replace("+00:00", "Z")


SnapshotDate = Annotated[datetime, PlainSerializer(_format_date, return_type=str, when_used="json")]


class StudentAnalyticsSnapshot(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    id: str = Field(alias="_id")
    student_id: str
    ranges: dict[str, JsonValue] | None = None
    heatmap: dict[str, JsonValue] | None = None
    study_activity: dict[str, JsonValue] | None = None
    created_at: SnapshotDate | None = None
    updated_at: SnapshotDate | None = None
    version: int | None = Field(default=None, alias="__v")


class TeacherStudentAnalyticsResponse(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    student_id: str
    analytics: StudentAnalyticsSnapshot | None


class StudentAnalyticsReader(Protocol):
    async def find_by_student_email(self, email: str) -> StudentAnalyticsSnapshot | None: ...


class StudentNotFound(Exception):
    pass


class GetTeacherStudentAnalytics:
    def __init__(
        self,
        access: TeacherClassStudentAccess,
        identity: IdentityService,
        snapshots: StudentAnalyticsReader,
    ):
        self.access = access
        self.identity = identity
        self.snapshots = snapshots

    async def execute(
        self, class_id: str, student_id: str, teacher_id: str, teacher_organization: str | None
    ) -> TeacherStudentAnalyticsResponse:
        classroom = await self.access.require_active_student(
            class_id, student_id, teacher_id, teacher_organization
        )
        student = await self.identity.get_user_by_id(student_id)
        if not student or student.role != "student" or not student.email:
            raise StudentNotFound("Student not found.")

        organization_id = classroom.organization_id or teacher_organization
        if (
            organization_id
            and student.organization_id
            and student.organization_id != organization_id
        ):
            raise PermissionDeniedException("Student is not an active member of this class.")

        snapshot = await self.snapshots.find_by_student_email(student.email.strip().lower())
        if snapshot is not None:
            entries = normalize_heatmap_entries(
                await self.identity.get_study_heatmap_entries(student.id)
            )
            if entries:
                snapshot.heatmap = build_yearly_heatmap(entries, datetime.now(UTC).year).model_dump(
                    by_alias=True
                )
                snapshot.study_activity = {
                    "entries": [
                        {"dateKey": day.isoformat(), "visited": True, "taskActiveMinutes": minutes}
                        for day, minutes in entries.items()
                    ]
                }
        return TeacherStudentAnalyticsResponse(student_id=student_id, analytics=snapshot)
