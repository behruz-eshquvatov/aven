from abc import ABC, abstractmethod

from app.modules.enrollment.domain.entities import ClassJoinRequest, ClassMembership


class IEnrollmentRepository(ABC):
    @abstractmethod
    async def create_membership(self, membership: ClassMembership) -> ClassMembership: ...

    @abstractmethod
    async def get_membership(self, class_id: str, student_id: str) -> ClassMembership | None: ...

    @abstractmethod
    async def get_active_student_membership(self, student_id: str) -> ClassMembership | None: ...

    @abstractmethod
    async def list_class_memberships(
        self, class_id: str, status: str | None = "active"
    ) -> list[ClassMembership]: ...

    @abstractmethod
    async def list_student_memberships(
        self, student_id: str, status: str | None = "active"
    ) -> list[ClassMembership]: ...

    @abstractmethod
    async def update_membership(self, membership: ClassMembership) -> ClassMembership: ...

    @abstractmethod
    async def create_join_request(self, join_request: ClassJoinRequest) -> ClassJoinRequest: ...

    @abstractmethod
    async def get_join_request_by_id(self, request_id: str) -> ClassJoinRequest | None: ...

    @abstractmethod
    async def get_pending_request(
        self, class_id: str, student_id: str
    ) -> ClassJoinRequest | None: ...

    @abstractmethod
    async def list_pending_requests(self, class_id: str) -> list[ClassJoinRequest]: ...

    @abstractmethod
    async def update_join_request(self, join_request: ClassJoinRequest) -> ClassJoinRequest: ...
