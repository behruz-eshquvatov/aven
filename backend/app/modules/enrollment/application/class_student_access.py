from typing import Protocol

from app.core.exceptions import PermissionDeniedException
from app.modules.classrooms.public import (
    ClassroomDTO,
    ClassroomNotFoundException,
    IClassroomService,
    UnauthorizedClassroomAccessException,
)


class ActiveStudentMemberships(Protocol):
    async def has_active_membership_for_teacher(
        self,
        class_id: str,
        teacher_id: str,
        student_id: str,
        *,
        allow_unassigned_teacher: bool = False,
    ) -> bool: ...


class TeacherClassStudentAccess:
    _denied_message = "Student is not an active member of this class."

    def __init__(self, classrooms: IClassroomService, enrollment: ActiveStudentMemberships):
        self.classrooms = classrooms
        self.enrollment = enrollment

    async def require_active_student(
        self,
        class_id: str,
        student_id: str,
        teacher_id: str,
        teacher_organization: str | None,
        *,
        allow_unassigned_teacher: bool = False,
    ) -> ClassroomDTO:
        try:
            classroom = await self.classrooms.verify_teacher_access(class_id, teacher_id)
        except (ClassroomNotFoundException, UnauthorizedClassroomAccessException):
            raise PermissionDeniedException(self._denied_message) from None

        if (
            classroom.organization_id
            and teacher_organization
            and classroom.organization_id != teacher_organization
        ):
            raise PermissionDeniedException(self._denied_message)

        if not await self.enrollment.has_active_membership_for_teacher(
            classroom.id, teacher_id, student_id, allow_unassigned_teacher=allow_unassigned_teacher
        ):
            raise PermissionDeniedException(self._denied_message)

        return classroom
