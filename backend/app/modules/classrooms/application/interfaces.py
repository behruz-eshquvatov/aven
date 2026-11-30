from abc import ABC, abstractmethod

from app.modules.classrooms.domain.entities import Classroom


class IClassroomRepository(ABC):
    @abstractmethod
    async def create(self, classroom: Classroom) -> Classroom: ...

    @abstractmethod
    async def get_by_id(self, classroom_id: str) -> Classroom | None: ...

    @abstractmethod
    async def list_by_teacher(self, teacher_id: str) -> list[Classroom]: ...

    @abstractmethod
    async def list_by_organization(
        self, organization_id: str, status: str | None = None
    ) -> list[Classroom]: ...

    @abstractmethod
    async def update(self, classroom: Classroom) -> Classroom: ...

    @abstractmethod
    async def count_active_members(self, classroom_id: str) -> int: ...

    @abstractmethod
    async def count_pending_requests(self, classroom_id: str) -> int: ...
