from datetime import UTC, datetime

from app.modules.classrooms.application.dtos import (
    ClassroomDTO,
    ClassroomOverviewDTO,
    CreateClassroomCommand,
    UpdateClassroomCommand,
)
from app.modules.classrooms.application.interfaces import IClassroomRepository
from app.modules.classrooms.domain.entities import Classroom, ClassroomStatus
from app.modules.classrooms.domain.exceptions import (
    ClassroomArchivedException,
    ClassroomNotFoundException,
    UnauthorizedClassroomAccessException,
)


def _to_dto(
    classroom: Classroom,
    active_count: int = 0,
    pending_count: int = 0,
) -> ClassroomDTO:
    return ClassroomDTO(
        id=classroom.id,
        name=classroom.name,
        teacher_id=classroom.teacher_id,
        organization_id=classroom.organization_id,
        description=classroom.description,
        start_time=classroom.start_time,
        status=classroom.status,
        active_students_count=active_count,
        active_members_count=active_count,
        pending_requests_count=pending_count,
        created_at=classroom.created_at,
        updated_at=classroom.updated_at,
    )


class CreateClassroomUseCase:
    def __init__(self, repo: IClassroomRepository):
        self.repo = repo

    async def execute(self, cmd: CreateClassroomCommand) -> ClassroomDTO:
        clean_name = cmd.name.strip()
        if not clean_name:
            from app.core.exceptions import ValidationException

            raise ValidationException("Class name is required.")

        classroom = Classroom(
            id="",
            name=clean_name,
            teacher_id=cmd.teacher_id,
            organization_id=cmd.organization_id,
            description=cmd.description.strip(),
            start_time=cmd.start_time.strip(),
            status=cmd.status or ClassroomStatus.ACTIVE.value,
        )
        created = await self.repo.create(classroom)
        return _to_dto(created)


class UpdateClassroomUseCase:
    def __init__(self, repo: IClassroomRepository):
        self.repo = repo

    async def execute(self, cmd: UpdateClassroomCommand) -> ClassroomDTO:
        classroom = await self.repo.get_by_id(cmd.classroom_id)
        if not classroom:
            raise ClassroomNotFoundException()

        if not cmd.is_admin and classroom.teacher_id != cmd.teacher_id:
            raise UnauthorizedClassroomAccessException()

        if classroom.is_archived():
            raise ClassroomArchivedException()

        if cmd.name is not None:
            clean_name = cmd.name.strip()
            if not clean_name:
                from app.core.exceptions import ValidationException

                raise ValidationException("Class name cannot be empty.")
            classroom.name = clean_name

        if cmd.description is not None:
            classroom.description = cmd.description.strip()

        if cmd.start_time is not None:
            classroom.start_time = cmd.start_time.strip()

        if cmd.status is not None:
            classroom.status = cmd.status

        classroom.updated_at = datetime.now(UTC)
        updated = await self.repo.update(classroom)
        active_count = await self.repo.count_active_members(updated.id)
        pending_count = await self.repo.count_pending_requests(updated.id)
        return _to_dto(updated, active_count, pending_count)


class ArchiveClassroomUseCase:
    def __init__(self, repo: IClassroomRepository):
        self.repo = repo

    async def execute(self, classroom_id: str, teacher_id: str, is_admin: bool = False) -> bool:
        classroom = await self.repo.get_by_id(classroom_id)
        if not classroom:
            raise ClassroomNotFoundException()

        if not is_admin and classroom.teacher_id != teacher_id:
            raise UnauthorizedClassroomAccessException()

        classroom.archive()
        await self.repo.update(classroom)
        return True


class GetClassroomUseCase:
    def __init__(self, repo: IClassroomRepository):
        self.repo = repo

    async def execute(self, classroom_id: str) -> ClassroomDTO:
        classroom = await self.repo.get_by_id(classroom_id)
        if not classroom:
            raise ClassroomNotFoundException()

        active_count = await self.repo.count_active_members(classroom.id)
        pending_count = await self.repo.count_pending_requests(classroom.id)
        return _to_dto(classroom, active_count, pending_count)


class ListTeacherClassroomsUseCase:
    def __init__(self, repo: IClassroomRepository):
        self.repo = repo

    async def execute(self, teacher_id: str) -> list[ClassroomDTO]:
        classes = await self.repo.list_by_teacher(teacher_id)
        results = []
        for c in classes:
            active_count = await self.repo.count_active_members(c.id)
            pending_count = await self.repo.count_pending_requests(c.id)
            results.append(_to_dto(c, active_count, pending_count))
        return results


class GetClassroomOverviewUseCase:
    def __init__(self, repo: IClassroomRepository):
        self.repo = repo

    async def execute(self, classroom_id: str) -> ClassroomOverviewDTO:
        classroom = await self.repo.get_by_id(classroom_id)
        if not classroom:
            raise ClassroomNotFoundException()

        active_count = await self.repo.count_active_members(classroom.id)
        pending_count = await self.repo.count_pending_requests(classroom.id)
        c_dto = _to_dto(classroom, active_count, pending_count)

        return ClassroomOverviewDTO(
            classroom=c_dto,
            active_students_count=active_count,
            active_members_count=active_count,
            pending_requests_count=pending_count,
            homework_units_count=0,
        )
