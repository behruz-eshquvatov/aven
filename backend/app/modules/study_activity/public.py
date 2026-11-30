from abc import ABC, abstractmethod
from typing import Any

from pymongo.asynchronous.database import AsyncDatabase

from app.modules.study_activity.application.dtos import (
    RecordStudyActivityCommand,
    StudyActivityEventDTO,
    StudyHeatmapResponseDTO,
)
from app.modules.study_activity.application.legacy_heatmap import (
    build_yearly_heatmap as build_yearly_heatmap,
)
from app.modules.study_activity.application.use_cases import (
    GetStudentStudyHeatmapUseCase,
    RecordStudyActivityUseCase,
)
from app.modules.study_activity.domain.heatmap import (
    normalize_heatmap_entries as normalize_heatmap_entries,
)
from app.modules.study_activity.infrastructure.repositories import PyMongoStudyActivityRepository


class IStudyActivityService(ABC):
    @abstractmethod
    async def record_activity(
        self,
        student_id: str,
        event_type: str,
        organization_id: str | None = None,
        source_resource_type: str | None = None,
        source_resource_id: str | None = None,
        duration_minutes: int = 0,
        metadata: dict[str, Any] | None = None,
    ) -> StudyActivityEventDTO:
        """Record an educational activity event across module boundaries."""
        pass

    @abstractmethod
    async def get_student_heatmap(
        self, student_id: str, days_back: int = 365
    ) -> StudyHeatmapResponseDTO:
        """Retrieve aggregated study activity heatmap across module boundaries."""
        pass


class StudyActivityService(IStudyActivityService):
    def __init__(self, db: AsyncDatabase):
        self.db = db
        self.repo = PyMongoStudyActivityRepository(db)
        self.use_case = RecordStudyActivityUseCase(self.repo)
        self.heatmap_use_case = GetStudentStudyHeatmapUseCase(self.repo)

    async def record_activity(
        self,
        student_id: str,
        event_type: str,
        organization_id: str | None = None,
        source_resource_type: str | None = None,
        source_resource_id: str | None = None,
        duration_minutes: int = 0,
        metadata: dict[str, Any] | None = None,
    ) -> StudyActivityEventDTO:
        cmd = RecordStudyActivityCommand(
            student_id=student_id,
            organization_id=organization_id,
            event_type=event_type,
            source_resource_type=source_resource_type,
            source_resource_id=source_resource_id,
            duration_minutes=duration_minutes,
            metadata=metadata or {},
        )
        return await self.use_case.execute(cmd)

    async def get_student_heatmap(
        self, student_id: str, days_back: int = 365
    ) -> StudyHeatmapResponseDTO:
        return await self.heatmap_use_case.execute(student_id=student_id, days_back=days_back)
