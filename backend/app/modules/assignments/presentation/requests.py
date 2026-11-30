from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CreateAssignmentRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, populate_by_name=True)

    title: str = Field(..., min_length=1, max_length=160)
    instructions: str | None = Field("", max_length=1000)
    assignment_type: str | None = Field("general", alias="assignmentType")
    content_ref_id: str | None = Field(None, alias="contentRefId")
    due_at: datetime | None = Field(None, alias="dueAt")
    status: str | None = "published"


class UpdateAssignmentRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, populate_by_name=True)

    title: str | None = Field(None, min_length=1, max_length=160)
    instructions: str | None = Field(None, max_length=1000)
    due_at: datetime | None = Field(None, alias="dueAt")
    status: str | None = None
