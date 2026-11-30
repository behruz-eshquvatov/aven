from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class StudyActivityEventDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(..., alias="_id", serialization_alias="_id")
    student_id: str = Field(..., alias="studentId")
    organization_id: str | None = Field(None, alias="organizationId")
    event_type: str = Field(..., alias="eventType")
    source_resource_type: str | None = Field(None, alias="sourceResourceType")
    source_resource_id: str | None = Field(None, alias="sourceResourceId")
    duration_minutes: int = Field(0, alias="durationMinutes")
    metadata: dict[str, Any] = Field(default_factory=dict)
    occurred_at: datetime = Field(..., alias="occurredAt")


class RecordStudyActivityCommand(BaseModel):
    student_id: str
    organization_id: str | None = None
    event_type: str
    source_resource_type: str | None = None
    source_resource_id: str | None = None
    duration_minutes: int = 0
    metadata: dict[str, Any] = Field(default_factory=dict)
    occurred_at: datetime | None = None


class StudyHeatmapDayDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    date: str  # YYYY-MM-DD
    minutes_spent: int = Field(0, alias="minutesSpent")
    events_count: int = Field(0, alias="eventsCount")


class StudyHeatmapResponseDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    heatmap: list[StudyHeatmapDayDTO]
    total_minutes: int = Field(0, alias="totalMinutes")
    active_days_count: int = Field(0, alias="activeDaysCount")
