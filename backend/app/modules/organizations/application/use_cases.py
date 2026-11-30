from datetime import UTC, datetime, timedelta

from app.modules.organizations.application.dtos import (
    AcceptInvitationCommand,
    AssignMembershipCommand,
    CreateInvitationCommand,
    CreateOrganizationCommand,
    OrganizationDTO,
    OrganizationInvitationDTO,
    OrganizationMembershipDTO,
    OrganizationSearchResultDTO,
    UpdateOrganizationCommand,
)
from app.modules.organizations.application.interfaces import (
    IInvitationRepository,
    IMembershipRepository,
    IOrganizationRepository,
)
from app.modules.organizations.domain.entities import (
    InvitationStatus,
    MembershipRole,
    MembershipStatus,
    Organization,
    OrganizationInvitation,
    OrganizationMembership,
    OrganizationStatus,
)
from app.modules.organizations.domain.exceptions import (
    InvalidMembershipRoleException,
    InvitationAlreadyAcceptedException,
    InvitationExpiredException,
    InvitationNotFoundException,
    MembershipNotFoundException,
    OrganizationAlreadyExistsException,
    OrganizationInactiveException,
    OrganizationNotFoundException,
)
from app.modules.organizations.domain.rules import (
    generate_invitation_token,
    hash_invitation_token,
    validate_organization_name,
)


def _to_org_dto(org: Organization) -> OrganizationDTO:
    return OrganizationDTO(
        id=org.id,
        name=org.name,
        normalized_name=org.normalized_name,
        status=org.status,
        settings=org.settings,
        created_at=org.created_at,
        updated_at=org.updated_at,
    )


def _to_membership_dto(
    mem: OrganizationMembership, org_name: str | None = None
) -> OrganizationMembershipDTO:
    return OrganizationMembershipDTO(
        id=mem.id,
        organization_id=mem.organization_id,
        organization_name=org_name,
        user_id=mem.user_id,
        role=mem.role,
        status=mem.status,
        created_at=mem.created_at,
        updated_at=mem.updated_at,
    )


class SearchOrganizationsUseCase:
    def __init__(self, org_repo: IOrganizationRepository):
        self.org_repo = org_repo

    async def execute(self, query: str = "", limit: int = 10) -> list[OrganizationSearchResultDTO]:
        orgs = await self.org_repo.search_active(query=query, limit=limit)
        return [
            OrganizationSearchResultDTO(
                _id=org.id,
                name=org.name,
                createdAt=org.created_at,
            )
            for org in orgs
        ]


class GetOrganizationUseCase:
    def __init__(self, org_repo: IOrganizationRepository):
        self.org_repo = org_repo

    async def execute(self, organization_id: str) -> OrganizationDTO:
        org = await self.org_repo.get_by_id(organization_id)
        if not org:
            raise OrganizationNotFoundException()
        return _to_org_dto(org)


class CreateOrganizationUseCase:
    def __init__(self, org_repo: IOrganizationRepository):
        self.org_repo = org_repo

    async def execute(self, cmd: CreateOrganizationCommand) -> OrganizationDTO:
        cleaned_name = validate_organization_name(cmd.name)
        normalized = cleaned_name.lower()

        existing = await self.org_repo.get_by_normalized_name(normalized)
        if existing:
            raise OrganizationAlreadyExistsException()

        org = Organization(
            id="",
            name=cleaned_name,
            normalized_name=normalized,
            status=cmd.status or OrganizationStatus.ACTIVE.value,
            settings=cmd.settings,
        )
        created = await self.org_repo.create(org)
        return _to_org_dto(created)


class UpdateOrganizationUseCase:
    def __init__(self, org_repo: IOrganizationRepository):
        self.org_repo = org_repo

    async def execute(self, cmd: UpdateOrganizationCommand) -> OrganizationDTO:
        org = await self.org_repo.get_by_id(cmd.organization_id)
        if not org:
            raise OrganizationNotFoundException()

        if cmd.name is not None:
            cleaned_name = validate_organization_name(cmd.name)
            normalized = cleaned_name.lower()
            if normalized != org.normalized_name:
                duplicate = await self.org_repo.get_by_normalized_name(normalized)
                if duplicate and duplicate.id != org.id:
                    raise OrganizationAlreadyExistsException()
                org.name = cleaned_name
                org.normalized_name = normalized

        if cmd.status is not None:
            if cmd.status not in (
                OrganizationStatus.ACTIVE.value,
                OrganizationStatus.INACTIVE.value,
            ):
                cmd.status = OrganizationStatus.ACTIVE.value
            org.status = cmd.status

        if cmd.settings is not None:
            org.settings.update(cmd.settings)

        updated = await self.org_repo.update(org)
        return _to_org_dto(updated)


class DeleteOrganizationUseCase:
    def __init__(self, org_repo: IOrganizationRepository):
        self.org_repo = org_repo

    async def execute(self, organization_id: str) -> bool:
        org = await self.org_repo.get_by_id(organization_id)
        if not org:
            raise OrganizationNotFoundException()
        return await self.org_repo.delete(organization_id)


class AssignMembershipUseCase:
    def __init__(
        self,
        org_repo: IOrganizationRepository,
        membership_repo: IMembershipRepository,
    ):
        self.org_repo = org_repo
        self.membership_repo = membership_repo

    async def execute(self, cmd: AssignMembershipCommand) -> OrganizationMembershipDTO:
        org = await self.org_repo.get_by_id(cmd.organization_id)
        if not org:
            raise OrganizationNotFoundException()
        if not org.is_active():
            raise OrganizationInactiveException()

        valid_roles = [r.value for r in MembershipRole]
        if cmd.role not in valid_roles:
            raise InvalidMembershipRoleException(f"Role must be one of: {valid_roles}")

        existing = await self.membership_repo.get_by_user_and_org(
            user_id=cmd.user_id, organization_id=cmd.organization_id
        )
        if existing:
            # Update role and status
            existing.role = cmd.role
            existing.status = cmd.status
            existing.updated_at = datetime.now(UTC)
            updated = await self.membership_repo.update(existing)
            return _to_membership_dto(updated, org.name)

        membership = OrganizationMembership(
            id="",
            organization_id=cmd.organization_id,
            user_id=cmd.user_id,
            role=cmd.role,
            status=cmd.status,
        )
        created = await self.membership_repo.create(membership)
        return _to_membership_dto(created, org.name)


class ListUserMembershipsUseCase:
    def __init__(
        self,
        org_repo: IOrganizationRepository,
        membership_repo: IMembershipRepository,
    ):
        self.org_repo = org_repo
        self.membership_repo = membership_repo

    async def execute(self, user_id: str) -> list[OrganizationMembershipDTO]:
        memberships = await self.membership_repo.list_by_user(user_id)
        results = []
        for mem in memberships:
            org = await self.org_repo.get_by_id(mem.organization_id)
            org_name = org.name if org else None
            results.append(_to_membership_dto(mem, org_name))
        return results


class ListOrganizationMembersUseCase:
    def __init__(self, membership_repo: IMembershipRepository):
        self.membership_repo = membership_repo

    async def execute(
        self, organization_id: str, status: str | None = None
    ) -> list[OrganizationMembershipDTO]:
        memberships = await self.membership_repo.list_by_org(organization_id, status=status)
        return [_to_membership_dto(m) for m in memberships]


class RemoveMembershipUseCase:
    def __init__(self, membership_repo: IMembershipRepository):
        self.membership_repo = membership_repo

    async def execute(self, user_id: str, organization_id: str) -> bool:
        membership = await self.membership_repo.get_by_user_and_org(user_id, organization_id)
        if not membership:
            raise MembershipNotFoundException()
        return await self.membership_repo.delete(user_id, organization_id)


class CreateInvitationUseCase:
    def __init__(
        self,
        org_repo: IOrganizationRepository,
        invitation_repo: IInvitationRepository,
    ):
        self.org_repo = org_repo
        self.invitation_repo = invitation_repo

    async def execute(self, cmd: CreateInvitationCommand) -> tuple[OrganizationInvitationDTO, str]:
        org = await self.org_repo.get_by_id(cmd.organization_id)
        if not org:
            raise OrganizationNotFoundException()
        if not org.is_active():
            raise OrganizationInactiveException()

        raw_token, token_hash = generate_invitation_token()
        expires_at = datetime.now(UTC) + timedelta(days=cmd.expires_in_days)

        invitation = OrganizationInvitation(
            id="",
            organization_id=cmd.organization_id,
            email=cmd.email.lower().strip(),
            role=cmd.role,
            token_hash=token_hash,
            status=InvitationStatus.PENDING.value,
            expires_at=expires_at,
            invited_by=cmd.invited_by_user_id,
        )
        created = await self.invitation_repo.create(invitation)

        dto = OrganizationInvitationDTO(
            id=created.id,
            organization_id=created.organization_id,
            email=created.email,
            role=created.role,
            status=created.status,
            expires_at=created.expires_at,
            invited_by=created.invited_by,
            created_at=created.created_at,
        )
        return dto, raw_token


class AcceptInvitationUseCase:
    def __init__(
        self,
        invitation_repo: IInvitationRepository,
        membership_repo: IMembershipRepository,
        org_repo: IOrganizationRepository,
    ):
        self.invitation_repo = invitation_repo
        self.membership_repo = membership_repo
        self.org_repo = org_repo

    async def execute(self, cmd: AcceptInvitationCommand) -> OrganizationMembershipDTO:
        token_hash = hash_invitation_token(cmd.token)
        invitation = await self.invitation_repo.get_by_token_hash(token_hash)
        if not invitation:
            raise InvitationNotFoundException()

        if invitation.status == InvitationStatus.ACCEPTED.value:
            raise InvitationAlreadyAcceptedException()

        if invitation.is_expired():
            invitation.status = InvitationStatus.EXPIRED.value
            await self.invitation_repo.update(invitation)
            raise InvitationExpiredException()

        # Mark accepted
        invitation.status = InvitationStatus.ACCEPTED.value
        await self.invitation_repo.update(invitation)

        # Create or update membership
        existing = await self.membership_repo.get_by_user_and_org(
            cmd.user_id, invitation.organization_id
        )
        if existing:
            existing.role = invitation.role
            existing.status = MembershipStatus.ACTIVE.value
            existing.updated_at = datetime.now(UTC)
            updated = await self.membership_repo.update(existing)
            return _to_membership_dto(updated)

        membership = OrganizationMembership(
            id="",
            organization_id=invitation.organization_id,
            user_id=cmd.user_id,
            role=invitation.role,
            status=MembershipStatus.ACTIVE.value,
        )
        created = await self.membership_repo.create(membership)
        return _to_membership_dto(created)


class VerifyTenantAccessUseCase:
    def __init__(
        self,
        org_repo: IOrganizationRepository,
        membership_repo: IMembershipRepository,
    ):
        self.org_repo = org_repo
        self.membership_repo = membership_repo

    async def execute(
        self,
        user_id: str,
        organization_id: str,
        allowed_roles: list[str] | None = None,
        is_platform_admin: bool = False,
    ) -> bool:
        if is_platform_admin:
            return True

        org = await self.org_repo.get_by_id(organization_id)
        if not org or not org.is_active():
            return False

        membership = await self.membership_repo.get_by_user_and_org(user_id, organization_id)
        if not membership or not membership.is_active():
            return False

        if allowed_roles and membership.role not in allowed_roles:
            return False

        return True
