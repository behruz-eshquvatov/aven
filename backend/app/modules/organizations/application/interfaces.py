from abc import ABC, abstractmethod

from app.modules.organizations.domain.entities import (
    Organization,
    OrganizationInvitation,
    OrganizationMembership,
)


class IOrganizationRepository(ABC):
    @abstractmethod
    async def create(self, organization: Organization) -> Organization: ...

    @abstractmethod
    async def get_by_id(self, organization_id: str) -> Organization | None: ...

    @abstractmethod
    async def get_by_normalized_name(self, normalized_name: str) -> Organization | None: ...

    @abstractmethod
    async def search_active(self, query: str, limit: int = 10) -> list[Organization]: ...

    @abstractmethod
    async def list_all(
        self, status: str | None = None, query: str | None = None
    ) -> list[Organization]: ...

    @abstractmethod
    async def update(self, organization: Organization) -> Organization: ...

    @abstractmethod
    async def delete(self, organization_id: str) -> bool: ...


class IMembershipRepository(ABC):
    @abstractmethod
    async def create(self, membership: OrganizationMembership) -> OrganizationMembership: ...

    @abstractmethod
    async def get_by_id(self, membership_id: str) -> OrganizationMembership | None: ...

    @abstractmethod
    async def get_by_user_and_org(
        self, user_id: str, organization_id: str
    ) -> OrganizationMembership | None: ...

    @abstractmethod
    async def list_by_user(self, user_id: str) -> list[OrganizationMembership]: ...

    @abstractmethod
    async def list_by_org(
        self, organization_id: str, status: str | None = None
    ) -> list[OrganizationMembership]: ...

    @abstractmethod
    async def update(self, membership: OrganizationMembership) -> OrganizationMembership: ...

    @abstractmethod
    async def delete(self, user_id: str, organization_id: str) -> bool: ...


class IInvitationRepository(ABC):
    @abstractmethod
    async def create(self, invitation: OrganizationInvitation) -> OrganizationInvitation: ...

    @abstractmethod
    async def get_by_token_hash(self, token_hash: str) -> OrganizationInvitation | None: ...

    @abstractmethod
    async def get_by_org_and_email(
        self, organization_id: str, email: str
    ) -> OrganizationInvitation | None: ...

    @abstractmethod
    async def update(self, invitation: OrganizationInvitation) -> OrganizationInvitation: ...
