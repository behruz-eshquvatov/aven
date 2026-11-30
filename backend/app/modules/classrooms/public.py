from abc import ABC, abstractmethod

from pymongo.asynchronous.database import AsyncDatabase

from app.modules.classrooms.application.dtos import ClassroomDTO
from app.modules.classrooms.application.use_cases import GetClassroomUseCase
from app.modules.classrooms.domain.exceptions import (
    ClassroomArchivedException,
    ClassroomNotFoundException,
    UnauthorizedClassroomAccessException,
)
from app.modules.classrooms.infrastructure.repositories import PyMongoClassroomRepository


class IClassroomService(ABC):
    @abstractmethod
    async def get_classroom(self, classroom_id: str) -> ClassroomDTO | None: ...

    @abstractmethod
    async def get_classroom_or_raise(self, classroom_id: str) -> ClassroomDTO: ...

    @abstractmethod
    async def is_classroom_active(self, classroom_id: str) -> bool: ...

    @abstractmethod
    async def verify_teacher_access(self, classroom_id: str, teacher_id: str) -> ClassroomDTO: ...


class ClassroomService(IClassroomService):
    def __init__(self, db: AsyncDatabase):
        self.repo = PyMongoClassroomRepository(db)

    async def list_active_by_ids(self, classroom_ids: set[str]) -> list[ClassroomDTO]:
        classrooms = await self.repo.list_active_by_ids(classroom_ids)
        return [
            ClassroomDTO(
                id=classroom.id,
                name=classroom.name,
                teacher_id=classroom.teacher_id,
                organization_id=classroom.organization_id,
                status=classroom.status,
            )
            for classroom in classrooms
        ]

    async def get_classroom(self, classroom_id: str) -> ClassroomDTO | None:
        use_case = GetClassroomUseCase(self.repo)
        try:
            return await use_case.execute(classroom_id)
        except ClassroomNotFoundException:
            return None

    async def get_classroom_or_raise(self, classroom_id: str) -> ClassroomDTO:
        use_case = GetClassroomUseCase(self.repo)
        return await use_case.execute(classroom_id)

    async def is_classroom_active(self, classroom_id: str) -> bool:
        classroom = await self.repo.get_by_id(classroom_id)
        return classroom is not None and classroom.is_active()

    async def verify_teacher_access(self, classroom_id: str, teacher_id: str) -> ClassroomDTO:
        classroom = await self.get_classroom_or_raise(classroom_id)
        if classroom.teacher_id != teacher_id:
            raise UnauthorizedClassroomAccessException()
        return classroom


__all__ = [
    "IClassroomService",
    "ClassroomService",
    "ClassroomDTO",
    "ClassroomNotFoundException",
    "UnauthorizedClassroomAccessException",
    "ClassroomArchivedException",
]
