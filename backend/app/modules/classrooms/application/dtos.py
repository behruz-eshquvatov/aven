from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ClassroomDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(..., alias="_id", serialization_alias="_id")
    name: str
    teacher_id: str = Field(..., alias="teacherId")
    organization_id: str | None = Field(None, alias="organizationId")
    description: str = ""
    start_time: str = Field("", alias="startTime")
    status: str = "active"
    active_students_count: int = Field(0, alias="activeStudentsCount")
    active_members_count: int = Field(0, alias="activeMembersCount")
    pending_requests_count: int = Field(0, alias="pendingRequestsCount")
    created_at: datetime | None = Field(None, alias="createdAt")
    updated_at: datetime | None = Field(None, alias="updatedAt")


class ClassroomOverviewDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    classroom: ClassroomDTO = Field(..., alias="class", serialization_alias="class")
    active_students_count: int = Field(0, alias="activeStudentsCount")
    active_members_count: int = Field(0, alias="activeMembersCount")
    pending_requests_count: int = Field(0, alias="pendingRequestsCount")
    homework_units_count: int = Field(0, alias="homeworkUnitsCount")


class CreateClassroomCommand(BaseModel):
    teacher_id: str
    organization_id: str | None = None
    name: str
    description: str = ""
    start_time: str = ""
    status: str = "active"


class UpdateClassroomCommand(BaseModel):
    classroom_id: str
    teacher_id: str
    name: str | None = None
    description: str | None = None
    start_time: str | None = None
    status: str | None = None
    is_admin: bool = False
