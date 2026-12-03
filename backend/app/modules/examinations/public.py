from abc import ABC, abstractmethod
from typing import Any, Literal

from pymongo.asynchronous.database import AsyncDatabase

from app.modules.examinations.application.dtos import AttemptResultDTO
from app.modules.examinations.application.use_cases import (
    GetAttemptResultUseCase,
    ListStudentAttemptsUseCase,
)
from app.modules.examinations.domain.entities import SectionType
from app.modules.examinations.domain.scoring import calculate_band_score
from app.modules.examinations.infrastructure.catalog_repository import PyMongoCatalogRepository
from app.modules.examinations.infrastructure.repositories import (
    PyMongoExaminationAttemptRepository,
)


class IExaminationService(ABC):
    @abstractmethod
    async def get_student_attempt_result(
        self, student_id: str, attempt_id: str
    ) -> AttemptResultDTO | None: ...

    @abstractmethod
    async def list_student_recent_attempts(
        self, student_id: str, limit: int = 10, status: Any = None
    ) -> list[AttemptResultDTO]: ...


class ExaminationCatalogService:
    def __init__(self, db: AsyncDatabase):
        self.repository = PyMongoCatalogRepository(db)

    async def get_result_titles(self, kind: str, ids: set[str]) -> dict[str, tuple[str, str]]:
        return await self.repository.get_result_titles(kind, ids)

    async def list_additional_task_refs(self, source: str, families: tuple[str, ...]) -> list[str]:
        return await self.repository.list_additional_task_refs(source, families)

    async def get_result_metadata(self, kind: str, ids: set[str]) -> dict[str, dict[str, Any]]:
        return await self.repository.get_result_metadata(kind, ids)

    def listening_band(self, correct_count: int, total_questions: int) -> float:
        return calculate_band_score(correct_count, total_questions, SectionType.LISTENING)

    async def list_curriculum_test_sources(
        self, section: Literal["reading", "listening"]
    ) -> list[dict[str, Any]]:
        return await self.repository.list_curriculum_test_sources(section)


class ExaminationService(IExaminationService):
    def __init__(self, db: AsyncDatabase):
        self.attempt_repo = PyMongoExaminationAttemptRepository(db)
        self.get_result_uc = GetAttemptResultUseCase(self.attempt_repo)
        self.list_uc = ListStudentAttemptsUseCase(self.attempt_repo)

    async def get_student_attempt_result(
        self, student_id: str, attempt_id: str
    ) -> AttemptResultDTO | None:
        try:
            return await self.get_result_uc.execute(attempt_id, student_id)
        except Exception:
            return None

    async def list_student_recent_attempts(
        self, student_id: str, limit: int = 10, status: Any = None
    ) -> list[AttemptResultDTO]:
        return await self.list_uc.execute(student_id, limit=limit, status=status)
