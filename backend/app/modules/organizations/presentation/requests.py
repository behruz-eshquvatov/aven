from typing import Any

from pydantic import BaseModel, EmailStr, Field


class CreateOrganizationRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    status: str | None = "active"
    settings: dict[str, Any] | None = Field(default_factory=dict)


class UpdateOrganizationRequest(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=120)
    status: str | None = None
    settings: dict[str, Any] | None = None


class AssignMemberRequest(BaseModel):
    user_id: str
    role: str = Field("student", description="Role: organization_admin, teacher, student")
    status: str | None = "active"


class CreateInvitationRequest(BaseModel):
    email: EmailStr
    role: str = Field("student", description="Role: organization_admin, teacher, student")
    expires_in_days: int | None = 7


class AcceptInvitationRequest(BaseModel):
    token: str
