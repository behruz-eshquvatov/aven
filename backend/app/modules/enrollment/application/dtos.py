from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_serializer


class ClassStudentItemDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    student_id: str = Field(..., alias="studentId")
    full_name: str = Field(..., alias="fullName")
    email: str
    status: str = "active"
    joined_at: datetime | None = Field(None, alias="joinedAt")


class ClassPendingRequestDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    request_id: str = Field(..., alias="requestId")
    student_id: str = Field(..., alias="studentId")
    full_name: str | None = Field(None, alias="fullName")
    email: str | None = None
    created_at: datetime | None = Field(None, alias="createdAt")

    @model_serializer(mode="wrap")
    def ser(self, handler):
        data = handler(self)
        if "requestId" in data and "_id" not in data:
            data["_id"] = data["requestId"]
        return data


class ClassMembershipItemDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    membership_id: str = Field(..., alias="_id", serialization_alias="_id")
    class_id: str = Field(..., alias="classId")
    class_name: str = Field(..., alias="className")
    teacher_id: str = Field(..., alias="teacherId")
    teacher_name: str | None = Field(None, alias="teacherName")
    status: str = "active"
    joined_at: datetime | None = Field(None, alias="joinedAt")


class EligibleStudentSearchResultDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    student_id: str = Field(..., alias="_id", serialization_alias="_id")
    full_name: str = Field(..., alias="fullName")
    email: str
    is_already_member: bool = Field(False, alias="isAlreadyMember")
    is_pending_request: bool = Field(False, alias="isPendingRequest")
