from abc import ABC, abstractmethod
from datetime import datetime

from app.modules.study_activity.application.dtos import StudyHeatmapDayDTO
from app.modules.study_activity.domain.entities import StudyActivityEvent


class IStudyActivityRepository(ABC):
    @abstractmethod
    async def record_event(self, event: StudyActivityEvent) -> StudyActivityEvent: ...

    @abstractmethod
    async def find_recent_duplicate(
        self,
        student_id: str,
        event_type: str,
        source_resource_id: str | None,
        window_seconds: int = 300,
    ) -> StudyActivityEvent | None: ...

    @abstractmethod
    async def get_heatmap_days(
        self, student_id: str, start_date: datetime, end_date: datetime
    ) -> list[StudyHeatmapDayDTO]: ...
