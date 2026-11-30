from abc import ABC, abstractmethod

from pymongo.asynchronous.database import AsyncDatabase

from app.modules.enrollment.application.class_student_access import (
    TeacherClassStudentAccess as TeacherClassStudentAccess,
)
from app.modules.enrollment.application.teacher_roster import TeacherRoster as TeacherRoster
from app.modules.enrollment.infrastructure.repositories import PyMongoEnrollmentRepository


class IEnrollmentService(ABC):
    @abstractmethod
    async def is_student_in_class(self, class_id: str, student_id: str) -> bool: ...

    @abstractmethod
    async def get_student_active_class_id(self, student_id: str) -> str | None: ...


class EnrollmentService(IEnrollmentService):
    def __init__(self, db: AsyncDatabase):
        self.repo = PyMongoEnrollmentRepository(db)

    async def list_teacher_directory_memberships(
        self, teacher_id: str, class_id: str, *, student_id: str = ""
    ) -> list[tuple[str, str]]:
        return await self.repo.list_teacher_directory_memberships(
            teacher_id, class_id, student_id=student_id
        )

    async def list_active_class_student_ids(
        self, class_id: str, teacher_id: str, *, allow_unassigned_teacher: bool = False
    ) -> list[str]:
        return await self.repo.list_active_class_student_ids(
            class_id, teacher_id, allow_unassigned_teacher=allow_unassigned_teacher
        )

    async def has_active_membership_for_teacher(
        self,
        class_id: str,
        teacher_id: str,
        student_id: str,
        *,
        allow_unassigned_teacher: bool = False,
    ) -> bool:
        return await self.repo.has_active_membership_for_teacher(
            class_id, teacher_id, student_id, allow_unassigned_teacher=allow_unassigned_teacher
        )

    async def is_student_in_class(self, class_id: str, student_id: str) -> bool:
        membership = await self.repo.get_membership(class_id, student_id)
        return membership is not None and membership.is_active()

    async def get_student_active_class_id(self, student_id: str) -> str | None:
        membership = await self.repo.get_active_student_membership(student_id)
        return membership.class_id if membership else None
