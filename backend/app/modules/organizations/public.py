from abc import ABC, abstractmethod

from pymongo.asynchronous.database import AsyncDatabase

from app.modules.organizations.application.dtos import (
    AssignMembershipCommand,
    OrganizationDTO,
    OrganizationMembershipDTO,
    OrganizationSearchResultDTO,
)
from app.modules.organizations.application.use_cases import (
    AssignMembershipUseCase,
    GetOrganizationUseCase,
    ListUserMembershipsUseCase,
    SearchOrganizationsUseCase,
    VerifyTenantAccessUseCase,
)
from app.modules.organizations.infrastructure.repositories import (
    PyMongoMembershipRepository,
    PyMongoOrganizationRepository,
)


class IOrganizationsService(ABC):
    @abstractmethod
    async def search_active_organizations(
        self, query: str = "", limit: int = 10
    ) -> list[OrganizationSearchResultDTO]: ...

    @abstractmethod
    async def get_organization(self, organization_id: str) -> OrganizationDTO | None: ...

    @abstractmethod
    async def get_user_membership(
        self, user_id: str, organization_id: str
    ) -> OrganizationMembershipDTO | None: ...

    @abstractmethod
    async def list_user_memberships(self, user_id: str) -> list[OrganizationMembershipDTO]: ...

    @abstractmethod
    async def assign_membership(
        self, user_id: str, organization_id: str, role: str, status: str = "active"
    ) -> OrganizationMembershipDTO: ...

    @abstractmethod
    async def verify_user_tenant_access(
        self,
        user_id: str,
        organization_id: str,
        allowed_roles: list[str] | None = None,
        is_platform_admin: bool = False,
    ) -> bool: ...


class OrganizationsService(IOrganizationsService):
    def __init__(self, db: AsyncDatabase):
        self.org_repo = PyMongoOrganizationRepository(db)
        self.membership_repo = PyMongoMembershipRepository(db)

    async def list_active_student_ids(self, organization_id: str | None) -> list[str]:
        return await self.membership_repo.list_active_student_ids(organization_id)

    async def search_active_organizations(
        self, query: str = "", limit: int = 10
    ) -> list[OrganizationSearchResultDTO]:
        use_case = SearchOrganizationsUseCase(self.org_repo)
        return await use_case.execute(query=query, limit=limit)

    async def get_organization(self, organization_id: str) -> OrganizationDTO | None:
        try:
            use_case = GetOrganizationUseCase(self.org_repo)
            return await use_case.execute(organization_id)
        except Exception:
            return None

    async def get_user_membership(
        self, user_id: str, organization_id: str
    ) -> OrganizationMembershipDTO | None:
        mem = await self.membership_repo.get_by_user_and_org(user_id, organization_id)
        if not mem:
            return None
        org = await self.org_repo.get_by_id(organization_id)
        return OrganizationMembershipDTO(
            id=mem.id,
            organization_id=mem.organization_id,
            organization_name=org.name if org else None,
            user_id=mem.user_id,
            role=mem.role,
            status=mem.status,
            created_at=mem.created_at,
            updated_at=mem.updated_at,
        )

    async def list_user_memberships(self, user_id: str) -> list[OrganizationMembershipDTO]:
        use_case = ListUserMembershipsUseCase(self.org_repo, self.membership_repo)
        return await use_case.execute(user_id)

    async def assign_membership(
        self, user_id: str, organization_id: str, role: str, status: str = "active"
    ) -> OrganizationMembershipDTO:
        use_case = AssignMembershipUseCase(self.org_repo, self.membership_repo)
        cmd = AssignMembershipCommand(
            organization_id=organization_id,
            user_id=user_id,
            role=role,
            status=status,
        )
        return await use_case.execute(cmd)

    async def verify_user_tenant_access(
        self,
        user_id: str,
        organization_id: str,
        allowed_roles: list[str] | None = None,
        is_platform_admin: bool = False,
    ) -> bool:
        use_case = VerifyTenantAccessUseCase(self.org_repo, self.membership_repo)
        return await use_case.execute(
            user_id=user_id,
            organization_id=organization_id,
            allowed_roles=allowed_roles,
            is_platform_admin=is_platform_admin,
        )
