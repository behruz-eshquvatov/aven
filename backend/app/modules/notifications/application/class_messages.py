from typing import Protocol

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from app.modules.classrooms.public import (
    ClassroomNotFoundException,
    IClassroomService,
    UnauthorizedClassroomAccessException,
)
from app.modules.enrollment.public import EnrollmentService
from app.modules.identity.public import IIdentityService


class ClassMessageRejected(ValueError):
    pass


class ClassMessageResult(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    message: str
    recipients_count: int


class ClassMessageRepository(Protocol):
    async def create_class_messages(
        self, recipient_ids: list[str], title: str, message: str, data: dict[str, str]
    ) -> int: ...


class SendClassMessage:
    def __init__(
        self,
        classrooms: IClassroomService,
        enrollment: EnrollmentService,
        identity: IIdentityService,
        notifications: ClassMessageRepository,
    ):
        self.classrooms = classrooms
        self.enrollment = enrollment
        self.identity = identity
        self.notifications = notifications

    async def execute(
        self, class_id: str, teacher_id: str, organization_id: str | None, message: str
    ) -> ClassMessageResult:
        try:
            classroom = await self.classrooms.verify_teacher_access(class_id, teacher_id)
        except UnauthorizedClassroomAccessException:
            raise ClassroomNotFoundException() from None
        if (
            classroom.organization_id
            and organization_id
            and classroom.organization_id != organization_id
        ):
            raise ClassroomNotFoundException()
        message = message.strip()[:500]
        if not message:
            raise ClassMessageRejected("Message is required.")
        recipients = await self.enrollment.list_active_class_student_ids(classroom.id, teacher_id)
        if not recipients:
            raise ClassMessageRejected("No active students in this class.")
        teacher = await self.identity.get_user_by_id(teacher_id)
        teacher_name = (teacher.full_name if teacher else "") or "Teacher"
        count = await self.notifications.create_class_messages(
            recipients,
            f"Message from {teacher_name}"[:200],
            message,
            {
                "classId": classroom.id,
                "className": classroom.name,
                "teacherId": teacher_id,
                "teacherName": teacher_name,
            },
        )
        return ClassMessageResult(message="Class message sent.", recipients_count=count)
