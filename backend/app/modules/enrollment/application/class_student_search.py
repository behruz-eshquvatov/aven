import asyncio
from datetime import UTC, datetime
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field, field_serializer
from pydantic.alias_generators import to_camel

from app.modules.classrooms.public import (
    ClassroomDTO,
    ClassroomNotFoundException,
    UnauthorizedClassroomAccessException,
)
from app.modules.enrollment.domain.entities import ClassJoinRequest, ClassMembership
from app.modules.identity.public import StudentContact


class SearchClassroom(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    id: str = Field(serialization_alias="_id")
    teacher_id: str
    organization_id: str
    name: str
    description: str
    start_time: str
    status: str
    created_at: datetime | None
    updated_at: datetime | None

    @field_serializer("created_at", "updated_at", when_used="json")
    def serialize_date(self, value: datetime | None) -> str | None:
        if value is None:
            return None
        value = value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
        return value.isoformat(timespec="milliseconds").replace("+00:00", "Z")


class StudentSearchRow(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    student_id: str
    full_name: str
    email: str
    in_class: bool
    class_membership_status: str | None
    assigned_class_id: str
    assigned_class_name: str
    assigned_elsewhere: bool
    pending_request_id: str
    pending_request_status: str | None
    can_invite: bool


class ClassStudentSearchResult(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    classroom: SearchClassroom = Field(serialization_alias="class")
    in_class: list[StudentSearchRow]
    others: list[StudentSearchRow]


class StudentDirectory(Protocol):
    async def search_active_students(
        self, organization_id: str | None, query: str, organization_member_ids: list[str]
    ) -> list[StudentContact]: ...


class SearchClassrooms(Protocol):
    async def verify_teacher_access(self, classroom_id: str, teacher_id: str) -> ClassroomDTO: ...

    async def list_active_by_ids(self, classroom_ids: set[str]) -> list[ClassroomDTO]: ...


class SearchEnrollment(Protocol):
    async def list_active_memberships_for_students(
        self, student_ids: list[str]
    ) -> list[ClassMembership]: ...

    async def list_pending_requests_for_students(
        self, class_id: str, student_ids: list[str]
    ) -> list[ClassJoinRequest]: ...


class OrganizationStudents(Protocol):
    async def list_active_student_ids(self, organization_id: str | None) -> list[str]: ...


class SearchClassStudents:
    def __init__(
        self,
        classrooms: SearchClassrooms,
        directory: StudentDirectory,
        enrollment: SearchEnrollment,
        organizations: OrganizationStudents,
    ):
        self.classrooms = classrooms
        self.directory = directory
        self.enrollment = enrollment
        self.organizations = organizations

    async def execute(
        self, class_id: str, teacher_id: str, teacher_organization: str | None, query: str
    ) -> ClassStudentSearchResult:
        try:
            classroom = await self.classrooms.verify_teacher_access(class_id, teacher_id)
        except UnauthorizedClassroomAccessException:
            raise ClassroomNotFoundException() from None
        if (
            classroom.organization_id
            and teacher_organization
            and (classroom.organization_id != teacher_organization)
        ):
            raise ClassroomNotFoundException()
        organization = classroom.organization_id or teacher_organization
        members = await self.organizations.list_active_student_ids(organization)
        students = await self.directory.search_active_students(
            organization, query.strip()[:120], members
        )
        class_info = SearchClassroom(
            id=classroom.id,
            teacher_id=classroom.teacher_id,
            organization_id=classroom.organization_id or "",
            name=classroom.name,
            description=classroom.description,
            start_time=classroom.start_time,
            status=classroom.status,
            created_at=classroom.created_at,
            updated_at=classroom.updated_at,
        )
        if not students:
            return ClassStudentSearchResult(classroom=class_info, in_class=[], others=[])
        students_ids = [student.id for student in students]
        memberships, pending = await asyncio.gather(
            self.enrollment.list_active_memberships_for_students(students_ids),
            self.enrollment.list_pending_requests_for_students(classroom.id, students_ids),
        )
        current_members = {item.student_id for item in memberships if item.class_id == classroom.id}
        active = await self.classrooms.list_active_by_ids({item.class_id for item in memberships})
        active_classes = {item.id: item for item in active}
        assigned: dict[str, ClassroomDTO] = {}
        for membership in memberships:
            matched_class = active_classes.get(membership.class_id)
            if matched_class and (
                membership.student_id not in assigned or matched_class.id == classroom.id
            ):
                assigned[membership.student_id] = matched_class
        requests = {item.student_id: item.id for item in pending}
        in_class, others = [], []
        for student in students:
            member = student.id in current_members
            request_id = requests.get(student.id, "")
            assignment = assigned.get(student.id)
            elsewhere = bool(assignment and assignment.id != classroom.id)
            visible = (
                assignment
                if assignment
                and (assignment.id == classroom.id or assignment.organization_id == organization)
                else None
            )
            row = StudentSearchRow(
                student_id=student.id,
                full_name=student.full_name,
                email=student.email,
                in_class=member,
                class_membership_status="active" if member else None,
                assigned_class_id=visible.id if visible else "",
                assigned_class_name=visible.name if visible else "",
                assigned_elsewhere=elsewhere,
                pending_request_id=request_id,
                pending_request_status="pending" if request_id else None,
                can_invite=not (member or request_id or elsewhere),
            )
            (in_class if member else others).append(row)
        return ClassStudentSearchResult(classroom=class_info, in_class=in_class, others=others)
