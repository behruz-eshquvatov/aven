from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from typing import Any, Protocol

from app.modules.assignments.domain.entities import Assignment, DailyTaskUnit


class StudentTaskAttemptRepository(Protocol):
    async def count(self, student_id: str, filters: dict[str, str]) -> int: ...

    async def list_page(
        self,
        student_id: str,
        filters: dict[str, str],
        *,
        offset: int,
        limit: int,
        include_result_links: bool = False,
    ) -> list[dict[str, Any]]: ...

    def iter_completed(self, student_id: str) -> AsyncIterator[dict[str, Any]]: ...

    def iter_completed_for_task(
        self, student_id: str, task_type: str, task_ref_id: str
    ) -> AsyncIterator[dict[str, Any]]: ...

    def iter_results_center_records(
        self, student_id: str, *, task: tuple[str, str] | None = None
    ) -> AsyncIterator[dict[str, Any]]: ...


class IAssignmentRepository(ABC):
    @abstractmethod
    async def create(self, assignment: Assignment) -> Assignment: ...

    @abstractmethod
    async def get_by_id(self, assignment_id: str) -> Assignment | None: ...

    @abstractmethod
    async def list_by_classroom(
        self, classroom_id: str, status: str | None = None
    ) -> list[Assignment]: ...

    @abstractmethod
    async def list_by_classrooms(
        self, classroom_ids: list[str], status: str | None = "published"
    ) -> list[Assignment]: ...

    @abstractmethod
    async def update(self, assignment: Assignment) -> Assignment: ...


class IDailyTaskUnitRepository(ABC):
    @abstractmethod
    async def list_units(self, status: str | None = None) -> list[DailyTaskUnit]: ...

    @abstractmethod
    async def get_unit_by_id(self, unit_id: str) -> DailyTaskUnit | None: ...
