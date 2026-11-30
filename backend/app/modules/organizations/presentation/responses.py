from pydantic import BaseModel

from app.modules.organizations.application.dtos import (
    OrganizationDTO,
    OrganizationInvitationDTO,
    OrganizationMembershipDTO,
    OrganizationSearchResultDTO,
)


class OrganizationSearchResponse(BaseModel):
    organizations: list[OrganizationSearchResultDTO]


class OrganizationDetailResponse(BaseModel):
    message: str | None = None
    organization: OrganizationDTO


class OrganizationListResponse(BaseModel):
    collection: str = "organizations"
    count: int
    organizations: list[OrganizationDTO]


class MembershipListResponse(BaseModel):
    count: int
    memberships: list[OrganizationMembershipDTO]


class MembershipDetailResponse(BaseModel):
    message: str | None = None
    membership: OrganizationMembershipDTO


class InvitationCreateResponse(BaseModel):
    message: str = "Invitation created successfully."
    invitation: OrganizationInvitationDTO
    invitation_token: str
