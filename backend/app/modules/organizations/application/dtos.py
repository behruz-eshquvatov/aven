from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class OrganizationDTO(BaseModel):
    id: str
    name: str
    normalized_name: str
    status: str
    settings: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime


class OrganizationSearchResultDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(..., alias="_id", serialization_alias="_id")
    name: str
    createdAt: datetime | None = None


class OrganizationMembershipDTO(BaseModel):
    id: str
    organization_id: str
    organization_name: str | None = None
    user_id: str
    user_email: str | None = None
    user_full_name: str | None = None
    role: str
    status: str
    created_at: datetime
    updated_at: datetime


class OrganizationInvitationDTO(BaseModel):
    id: str
    organization_id: str
    email: str
    role: str
    status: str
    expires_at: datetime
    invited_by: str | None = None
    created_at: datetime


class CreateOrganizationCommand(BaseModel):
    name: str
    status: str = "active"
    settings: dict[str, Any] = Field(default_factory=dict)


class UpdateOrganizationCommand(BaseModel):
    organization_id: str
    name: str | None = None
    status: str | None = None
    settings: dict[str, Any] | None = None


class AssignMembershipCommand(BaseModel):
    organization_id: str
    user_id: str
    role: str = "student"
    status: str = "active"


class CreateInvitationCommand(BaseModel):
    organization_id: str
    email: str
    role: str = "student"
    invited_by_user_id: str
    expires_in_days: int = 7


class AcceptInvitationCommand(BaseModel):
    token: str
    user_id: str
