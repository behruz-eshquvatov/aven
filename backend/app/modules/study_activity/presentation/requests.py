from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class RecordStudyActivityRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, populate_by_name=True)

    event_type: str = Field(..., alias="eventType")
    source_resource_type: str | None = Field(None, alias="sourceResourceType")
    source_resource_id: str | None = Field(None, alias="sourceResourceId")
    duration_minutes: int = Field(0, alias="durationMinutes", ge=0)
    metadata: dict[str, Any] = Field(default_factory=dict)
    occurred_at: datetime | None = Field(None, alias="occurredAt")
