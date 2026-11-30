from pydantic import BaseModel, ConfigDict, Field

from app.modules.study_activity.application.dtos import StudyActivityEventDTO, StudyHeatmapDayDTO


class StudyActivityEventResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    event: StudyActivityEventDTO


class StudyHeatmapResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    heatmap: list[StudyHeatmapDayDTO]
    total_minutes: int = Field(0, alias="totalMinutes")
    active_days_count: int = Field(0, alias="activeDaysCount")
