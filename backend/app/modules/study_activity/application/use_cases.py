from datetime import UTC, datetime, timedelta

from app.modules.study_activity.application.dtos import (
    RecordStudyActivityCommand,
    StudyActivityEventDTO,
    StudyHeatmapResponseDTO,
)
from app.modules.study_activity.application.interfaces import IStudyActivityRepository
from app.modules.study_activity.domain.entities import StudyActivityEvent, StudyActivityType
from app.modules.study_activity.domain.exceptions import InvalidActivityEventException


def _to_event_dto(e: StudyActivityEvent) -> StudyActivityEventDTO:
    return StudyActivityEventDTO(
        id=e.id,
        student_id=e.student_id,
        organization_id=e.organization_id,
        event_type=e.event_type,
        source_resource_type=e.source_resource_type,
        source_resource_id=e.source_resource_id,
        duration_minutes=e.duration_minutes,
        metadata=e.metadata,
        occurred_at=e.occurred_at,
    )


class RecordStudyActivityUseCase:
    def __init__(self, repo: IStudyActivityRepository):
        self.repo = repo

    async def execute(self, cmd: RecordStudyActivityCommand) -> StudyActivityEventDTO:
        valid_types = [t.value for t in StudyActivityType]
        if cmd.event_type not in valid_types:
            raise InvalidActivityEventException(
                f"Invalid event type '{cmd.event_type}'. Must be one of: {valid_types}"
            )

        # Check duplicate suppression within 5 minutes for idempotent recording
        existing = await self.repo.find_recent_duplicate(
            student_id=cmd.student_id,
            event_type=cmd.event_type,
            source_resource_id=cmd.source_resource_id,
            window_seconds=300,
        )
        if existing:
            return _to_event_dto(existing)

        now = datetime.now(UTC)
        event = StudyActivityEvent(
            id="",
            student_id=cmd.student_id,
            organization_id=cmd.organization_id,
            event_type=cmd.event_type,
            source_resource_type=cmd.source_resource_type,
            source_resource_id=cmd.source_resource_id,
            duration_minutes=max(cmd.duration_minutes, 0),
            metadata=cmd.metadata,
            occurred_at=cmd.occurred_at or now,
            recorded_at=now,
        )
        created = await self.repo.record_event(event)
        return _to_event_dto(created)


class GetStudentStudyHeatmapUseCase:
    def __init__(self, repo: IStudyActivityRepository):
        self.repo = repo

    async def execute(
        self,
        student_id: str,
        days_back: int = 365,
    ) -> StudyHeatmapResponseDTO:
        end_date = datetime.now(UTC)
        start_date = end_date - timedelta(days=days_back)

        days = await self.repo.get_heatmap_days(
            student_id=student_id,
            start_date=start_date,
            end_date=end_date,
        )

        total_minutes = sum(d.minutes_spent for d in days)
        active_days = sum(1 for d in days if d.minutes_spent > 0)

        return StudyHeatmapResponseDTO(
            heatmap=days,
            total_minutes=total_minutes,
            active_days_count=active_days,
        )
