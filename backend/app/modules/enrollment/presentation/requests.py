from pydantic import BaseModel, ConfigDict, Field


class InviteStudentRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, populate_by_name=True)

    student_id: str | None = Field(None, alias="studentId")
    email: str | None = None

    @property
    def identifier(self) -> str:
        return (self.student_id or self.email or "").strip()


class RespondJoinRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    action: str = Field(..., description="'accept' or 'reject'")


class LeaveClassRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    reason: str | None = None
