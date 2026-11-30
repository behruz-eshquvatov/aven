from app.modules.assignments.application.dtos import (
    AssignmentDTO,
    CreateAssignmentCommand,
    UpdateAssignmentCommand,
)
from app.modules.assignments.application.interfaces import IAssignmentRepository
from app.modules.assignments.domain.entities import Assignment, AssignmentStatus
from app.modules.assignments.domain.exceptions import (
    AssignmentNotFoundException,
    UnauthorizedAssignmentAccessException,
)
from app.modules.classrooms.public import IClassroomService
from app.modules.enrollment.public import IEnrollmentService


def _to_assignment_dto(a: Assignment) -> AssignmentDTO:
    return AssignmentDTO(
        id=a.id,
        classroom_id=a.classroom_id,
        teacher_id=a.teacher_id,
        organization_id=a.organization_id,
        title=a.title,
        instructions=a.instructions,
        assignment_type=a.assignment_type,
        content_ref_id=a.content_ref_id,
        due_at=a.due_at,
        status=a.status,
        created_at=a.created_at,
        updated_at=a.updated_at,
    )


class CreateAssignmentUseCase:
    def __init__(
        self,
        assignment_repo: IAssignmentRepository,
        classroom_service: IClassroomService,
    ):
        self.assignment_repo = assignment_repo
        self.classroom_service = classroom_service

    async def execute(self, cmd: CreateAssignmentCommand) -> AssignmentDTO:
        classroom = await self.classroom_service.verify_teacher_access(
            cmd.classroom_id, cmd.teacher_id
        )

        assignment = Assignment(
            id="",
            classroom_id=cmd.classroom_id,
            teacher_id=cmd.teacher_id,
            organization_id=cmd.organization_id or classroom.organization_id,
            title=cmd.title.strip(),
            instructions=cmd.instructions.strip(),
            assignment_type=cmd.assignment_type,
            content_ref_id=cmd.content_ref_id,
            due_at=cmd.due_at,
            status=cmd.status or AssignmentStatus.PUBLISHED.value,
        )
        created = await self.assignment_repo.create(assignment)
        return _to_assignment_dto(created)


class UpdateAssignmentUseCase:
    def __init__(self, assignment_repo: IAssignmentRepository):
        self.assignment_repo = assignment_repo

    async def execute(self, cmd: UpdateAssignmentCommand) -> AssignmentDTO:
        assignment = await self.assignment_repo.get_by_id(cmd.assignment_id)
        if not assignment:
            raise AssignmentNotFoundException()

        if assignment.teacher_id != cmd.teacher_id:
            raise UnauthorizedAssignmentAccessException()

        if cmd.title is not None:
            assignment.title = cmd.title.strip()
        if cmd.instructions is not None:
            assignment.instructions = cmd.instructions.strip()
        if cmd.due_at is not None:
            assignment.due_at = cmd.due_at
        if cmd.status is not None:
            assignment.status = cmd.status

        updated = await self.assignment_repo.update(assignment)
        return _to_assignment_dto(updated)


class ListClassAssignmentsUseCase:
    def __init__(
        self,
        assignment_repo: IAssignmentRepository,
        classroom_service: IClassroomService,
    ):
        self.assignment_repo = assignment_repo
        self.classroom_service = classroom_service

    async def execute(
        self, classroom_id: str, teacher_id: str | None = None
    ) -> list[AssignmentDTO]:
        if teacher_id:
            await self.classroom_service.verify_teacher_access(classroom_id, teacher_id)
        else:
            await self.classroom_service.get_classroom_or_raise(classroom_id)

        assignments = await self.assignment_repo.list_by_classroom(classroom_id)
        return [_to_assignment_dto(a) for a in assignments]


class ListStudentAssignmentsUseCase:
    def __init__(
        self,
        assignment_repo: IAssignmentRepository,
        enrollment_service: IEnrollmentService,
    ):
        self.assignment_repo = assignment_repo
        self.enrollment_service = enrollment_service

    async def execute(self, student_id: str) -> list[AssignmentDTO]:
        class_id = await self.enrollment_service.get_student_active_class_id(student_id)
        if not class_id:
            return []
        assignments = await self.assignment_repo.list_by_classrooms([class_id], status="published")
        return [_to_assignment_dto(a) for a in assignments]
