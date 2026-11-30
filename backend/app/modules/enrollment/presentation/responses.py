from pydantic import BaseModel, ConfigDict, Field

from app.modules.classrooms.public import ClassroomDTO
from app.modules.enrollment.application.dtos import (
    ClassMembershipItemDTO,
    ClassPendingRequestDTO,
    ClassStudentItemDTO,
)


class ClassStudentsResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    classroom: ClassroomDTO = Field(..., alias="class", serialization_alias="class")
    students: list[ClassStudentItemDTO]
    pending_requests: list[ClassPendingRequestDTO] = Field(
        default_factory=list,
        alias="pendingRequests",
        serialization_alias="pendingRequests",
    )


class StudentMembershipsResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    memberships: list[ClassMembershipItemDTO]


class SimpleMessageResponse(BaseModel):
    message: str
