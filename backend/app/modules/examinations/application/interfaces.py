from abc import ABC, abstractmethod
from typing import Any

from app.modules.examinations.domain.entities import (
    ExaminationAttempt,
    QuestionSnapshotItem,
    SectionType,
)


class IExaminationAttemptRepository(ABC):
    @abstractmethod
    async def get_by_id(self, attempt_id: str) -> ExaminationAttempt | None: ...

    @abstractmethod
    async def get_active_attempt(
        self, student_id: str, test_id: str
    ) -> ExaminationAttempt | None: ...

    @abstractmethod
    async def list_by_student(
        self,
        student_id: str,
        limit: int = 50,
        status: Any = None,
    ) -> list[ExaminationAttempt]: ...

    @abstractmethod
    async def count_attempts(self, student_id: str, test_id: str) -> int: ...

    @abstractmethod
    async def list_by_assignment(
        self, assignment_id: str, limit: int = 200
    ) -> list[ExaminationAttempt]: ...

    @abstractmethod
    async def count_assignment_attempts(self, student_id: str, assignment_id: str) -> int: ...

    @abstractmethod
    async def save(self, attempt: ExaminationAttempt) -> None: ...

    @abstractmethod
    async def update_answers(self, attempt_id: str, answers: dict[str, Any]) -> None: ...


class IContentRepository(ABC):
    @abstractmethod
    async def get_test_snapshot(
        self, test_id: str, section: SectionType
    ) -> tuple[str, list[QuestionSnapshotItem], int]:
        """Load test title, question snapshot list, and default duration seconds for an exam."""
        ...
