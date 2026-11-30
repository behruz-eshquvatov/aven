from fastapi import APIRouter, Depends, Query, status
from pymongo.asynchronous.database import AsyncDatabase

from app.core.dependencies import AuthenticatedUser, get_current_user, get_db, require_roles
from app.core.exceptions import PermissionDeniedException
from app.modules.organizations.application.dtos import (
    AcceptInvitationCommand,
    AssignMembershipCommand,
    CreateInvitationCommand,
    CreateOrganizationCommand,
    UpdateOrganizationCommand,
)
from app.modules.organizations.application.use_cases import (
    AcceptInvitationUseCase,
    AssignMembershipUseCase,
    CreateInvitationUseCase,
    CreateOrganizationUseCase,
    DeleteOrganizationUseCase,
    GetOrganizationUseCase,
    ListOrganizationMembersUseCase,
    RemoveMembershipUseCase,
    SearchOrganizationsUseCase,
    UpdateOrganizationUseCase,
)
from app.modules.organizations.domain.entities import MembershipRole
from app.modules.organizations.infrastructure.repositories import (
    PyMongoInvitationRepository,
    PyMongoMembershipRepository,
    PyMongoOrganizationRepository,
)
from app.modules.organizations.presentation.requests import (
    AcceptInvitationRequest,
    AssignMemberRequest,
    CreateInvitationRequest,
    CreateOrganizationRequest,
    UpdateOrganizationRequest,
)
from app.modules.organizations.presentation.responses import (
    InvitationCreateResponse,
    MembershipDetailResponse,
    MembershipListResponse,
    OrganizationDetailResponse,
    OrganizationListResponse,
    OrganizationSearchResponse,
)
from app.modules.organizations.public import OrganizationsService

router = APIRouter(prefix="/organizations", tags=["Organizations & Multi-Tenancy"])


@router.get("/search", response_model=OrganizationSearchResponse)
async def search_organizations(
    q: str | None = Query("", description="Search term for organization name"),
    limit: int = Query(10, ge=1, le=50),
    db: AsyncDatabase = Depends(get_db),
):
    """
    Public search endpoint for registered active organizations.
    Used by registration forms (e.g. TeacherRegistrationPage).
    """
    use_case = SearchOrganizationsUseCase(PyMongoOrganizationRepository(db))
    results = await use_case.execute(query=q or "", limit=limit)
    return OrganizationSearchResponse(organizations=results)


@router.get("/my-memberships", response_model=MembershipListResponse)
async def get_my_memberships(
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    """List all organization memberships and assigned roles for the current user."""
    service = OrganizationsService(db)
    memberships = await service.list_user_memberships(current_user.id)
    return MembershipListResponse(count=len(memberships), memberships=memberships)


@router.get("", response_model=OrganizationListResponse)
async def list_organizations(
    q: str | None = Query(None, description="Search term"),
    status: str | None = Query("active", description="Status filter"),
    current_user: AuthenticatedUser = Depends(require_roles("platform_admin")),
    db: AsyncDatabase = Depends(get_db),
):
    """Platform admin endpoint to list and audit all organizations."""
    repo = PyMongoOrganizationRepository(db)
    orgs = await repo.list_all(status=status, query=q)
    dtos = [
        GetOrganizationUseCase(repo)._to_dto(o)
        if hasattr(GetOrganizationUseCase(repo), "_to_dto")
        else OrganizationDetailResponse(
            organization=repo._doc_to_entity(o.to_dict() if hasattr(o, "to_dict") else vars(o))
        ).organization
        for o in orgs
    ]
    # Use repo entities directly mapped to DTOs
    from app.modules.organizations.application.use_cases import _to_org_dto

    dtos = [_to_org_dto(o) for o in orgs]
    return OrganizationListResponse(count=len(dtos), organizations=dtos)


@router.post("", response_model=OrganizationDetailResponse, status_code=status.HTTP_201_CREATED)
async def create_organization(
    payload: CreateOrganizationRequest,
    current_user: AuthenticatedUser = Depends(require_roles("platform_admin")),
    db: AsyncDatabase = Depends(get_db),
):
    """Create a new tenant organization (platform admin restricted)."""
    use_case = CreateOrganizationUseCase(PyMongoOrganizationRepository(db))
    cmd = CreateOrganizationCommand(
        name=payload.name,
        status=payload.status or "active",
        settings=payload.settings or {},
    )
    created = await use_case.execute(cmd)
    return OrganizationDetailResponse(
        message="Organization created successfully.", organization=created
    )


@router.get("/{organization_id}", response_model=OrganizationDetailResponse)
async def get_organization(
    organization_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    """Get organization details. Requires tenant membership or platform_admin."""
    service = OrganizationsService(db)
    has_access = await service.verify_user_tenant_access(
        user_id=current_user.id,
        organization_id=organization_id,
        is_platform_admin=(current_user.role == "platform_admin"),
    )
    if not has_access:
        raise PermissionDeniedException("You are not a member of this organization.")

    use_case = GetOrganizationUseCase(PyMongoOrganizationRepository(db))
    org = await use_case.execute(organization_id)
    return OrganizationDetailResponse(organization=org)


@router.patch("/{organization_id}", response_model=OrganizationDetailResponse)
async def update_organization(
    organization_id: str,
    payload: UpdateOrganizationRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    """Update organization. Requires platform_admin or organization_admin."""
    service = OrganizationsService(db)
    has_access = await service.verify_user_tenant_access(
        user_id=current_user.id,
        organization_id=organization_id,
        allowed_roles=[MembershipRole.ORGANIZATION_ADMIN.value],
        is_platform_admin=(current_user.role == "platform_admin"),
    )
    if not has_access:
        raise PermissionDeniedException("Requires organization_admin or platform_admin.")

    use_case = UpdateOrganizationUseCase(PyMongoOrganizationRepository(db))
    cmd = UpdateOrganizationCommand(
        organization_id=organization_id,
        name=payload.name,
        status=payload.status,
        settings=payload.settings,
    )
    updated = await use_case.execute(cmd)
    return OrganizationDetailResponse(
        message="Organization updated successfully.", organization=updated
    )


@router.delete("/{organization_id}", status_code=status.HTTP_200_OK)
async def delete_organization(
    organization_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("platform_admin")),
    db: AsyncDatabase = Depends(get_db),
):
    """Delete organization (platform admin restricted)."""
    use_case = DeleteOrganizationUseCase(PyMongoOrganizationRepository(db))
    await use_case.execute(organization_id)
    return {"message": "Organization deleted successfully."}


@router.get("/{organization_id}/members", response_model=MembershipListResponse)
async def list_organization_members(
    organization_id: str,
    status_filter: str | None = Query(None, alias="status"),
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    """List members of an organization. Requires organization_admin or teacher."""
    service = OrganizationsService(db)
    has_access = await service.verify_user_tenant_access(
        user_id=current_user.id,
        organization_id=organization_id,
        allowed_roles=[MembershipRole.ORGANIZATION_ADMIN.value, MembershipRole.TEACHER.value],
        is_platform_admin=(current_user.role == "platform_admin"),
    )
    if not has_access:
        raise PermissionDeniedException("Not authorized to view organization members.")

    use_case = ListOrganizationMembersUseCase(PyMongoMembershipRepository(db))
    members = await use_case.execute(organization_id, status=status_filter)
    return MembershipListResponse(count=len(members), memberships=members)


@router.post("/{organization_id}/members", response_model=MembershipDetailResponse)
async def assign_organization_member(
    organization_id: str,
    payload: AssignMemberRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    """Assign or update member role. Requires organization_admin or platform_admin."""
    service = OrganizationsService(db)
    has_access = await service.verify_user_tenant_access(
        user_id=current_user.id,
        organization_id=organization_id,
        allowed_roles=[MembershipRole.ORGANIZATION_ADMIN.value],
        is_platform_admin=(current_user.role == "platform_admin"),
    )
    if not has_access:
        raise PermissionDeniedException("Requires organization_admin or platform_admin.")

    use_case = AssignMembershipUseCase(
        org_repo=PyMongoOrganizationRepository(db),
        membership_repo=PyMongoMembershipRepository(db),
    )
    cmd = AssignMembershipCommand(
        organization_id=organization_id,
        user_id=payload.user_id,
        role=payload.role,
        status=payload.status or "active",
    )
    membership = await use_case.execute(cmd)
    return MembershipDetailResponse(message="Member assigned successfully.", membership=membership)


@router.delete("/{organization_id}/members/{user_id}", status_code=status.HTTP_200_OK)
async def remove_organization_member(
    organization_id: str,
    user_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    """Remove member from organization. Requires organization_admin or platform_admin."""
    service = OrganizationsService(db)
    has_access = await service.verify_user_tenant_access(
        user_id=current_user.id,
        organization_id=organization_id,
        allowed_roles=[MembershipRole.ORGANIZATION_ADMIN.value],
        is_platform_admin=(current_user.role == "platform_admin"),
    )
    if not has_access:
        raise PermissionDeniedException("Requires organization_admin or platform_admin.")

    use_case = RemoveMembershipUseCase(PyMongoMembershipRepository(db))
    await use_case.execute(user_id=user_id, organization_id=organization_id)
    return {"message": "Member removed from organization."}


@router.post(
    "/{organization_id}/invitations",
    response_model=InvitationCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_organization_invitation(
    organization_id: str,
    payload: CreateInvitationRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    """Create invitation to join organization. Requires organization_admin or platform_admin."""
    service = OrganizationsService(db)
    has_access = await service.verify_user_tenant_access(
        user_id=current_user.id,
        organization_id=organization_id,
        allowed_roles=[MembershipRole.ORGANIZATION_ADMIN.value],
        is_platform_admin=(current_user.role == "platform_admin"),
    )
    if not has_access:
        raise PermissionDeniedException("Requires organization_admin or platform_admin.")

    use_case = CreateInvitationUseCase(
        org_repo=PyMongoOrganizationRepository(db),
        invitation_repo=PyMongoInvitationRepository(db),
    )
    cmd = CreateInvitationCommand(
        organization_id=organization_id,
        email=payload.email,
        role=payload.role,
        invited_by_user_id=current_user.id,
        expires_in_days=payload.expires_in_days or 7,
    )
    invitation_dto, raw_token = await use_case.execute(cmd)
    return InvitationCreateResponse(
        message="Invitation created successfully.",
        invitation=invitation_dto,
        invitation_token=raw_token,
    )


@router.post("/invitations/accept", response_model=MembershipDetailResponse)
async def accept_organization_invitation(
    payload: AcceptInvitationRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    """Accept an organization invitation using the invitation token."""
    use_case = AcceptInvitationUseCase(
        invitation_repo=PyMongoInvitationRepository(db),
        membership_repo=PyMongoMembershipRepository(db),
        org_repo=PyMongoOrganizationRepository(db),
    )
    cmd = AcceptInvitationCommand(
        token=payload.token,
        user_id=current_user.id,
    )
    membership = await use_case.execute(cmd)
    return MembershipDetailResponse(
        message="Invitation accepted and organization membership activated.",
        membership=membership,
    )
