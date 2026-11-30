from pydantic import BaseModel, ConfigDict, Field


class CreateClassroomRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, populate_by_name=True)

    name: str = Field(..., min_length=1, max_length=120)
    description: str | None = Field("", max_length=400)
    start_time: str | None = Field("", alias="startTime", max_length=30)
    status: str | None = "active"
    organization_id: str | None = Field(None, alias="organizationId")


class UpdateClassroomRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, populate_by_name=True)

    name: str | None = Field(None, min_length=1, max_length=120)
    description: str | None = Field(None, max_length=400)
    start_time: str | None = Field(None, alias="startTime", max_length=30)
    status: str | None = None
