from abc import ABC, abstractmethod
from datetime import datetime

from app.modules.identity.domain.entities import EmailOtp, RefreshSession, User


class IUserRepository(ABC):
    @abstractmethod
    async def get_by_id(self, user_id: str) -> User | None: ...

    @abstractmethod
    async def get_by_email(self, email: str) -> User | None: ...

    @abstractmethod
    async def create(self, user: User) -> User: ...

    @abstractmethod
    async def update(self, user: User) -> User: ...

    @abstractmethod
    async def update_password(self, user_id: str, new_password_hash: str) -> bool: ...

    @abstractmethod
    async def update_legacy_refresh_token_hash(self, user_id: str, new_hash: str) -> None: ...


class IRefreshSessionRepository(ABC):
    @abstractmethod
    async def create(self, session: RefreshSession) -> RefreshSession: ...

    @abstractmethod
    async def get_by_family_id(self, family_id: str) -> RefreshSession | None: ...

    @abstractmethod
    async def get_by_token_hash(self, token_hash: str) -> RefreshSession | None: ...

    @abstractmethod
    async def update(self, session: RefreshSession) -> None: ...

    @abstractmethod
    async def rotate_session(
        self,
        session_id: str,
        expected_token_hash: str,
        new_token_hash: str,
        new_expires_at: datetime,
    ) -> bool: ...

    @abstractmethod
    async def revoke_session(self, session_id: str, reason: str = "revoked") -> bool: ...

    @abstractmethod
    async def revoke_family(self, family_id: str, reason: str = "revoked") -> None: ...

    @abstractmethod
    async def revoke_all_user_sessions(self, user_id: str, reason: str = "revoked") -> None: ...


class IEmailOtpRepository(ABC):
    @abstractmethod
    async def create(self, otp: EmailOtp) -> EmailOtp: ...

    @abstractmethod
    async def get_latest_usable(self, email: str, purpose: str = "register") -> EmailOtp | None: ...

    @abstractmethod
    async def consume_valid_otp(
        self, email: str, raw_code: str, purpose: str = "register"
    ) -> EmailOtp | None: ...

    @abstractmethod
    async def update(self, otp: EmailOtp) -> None: ...

    @abstractmethod
    async def record_failed_attempt(
        self, email: str, purpose: str = "register", max_attempts: int = 5
    ) -> int | None: ...


class IEmailGateway(ABC):
    @abstractmethod
    async def send_otp(self, email: str, code: str, full_name: str) -> bool: ...

    @abstractmethod
    async def send_password_reset(self, email: str, reset_url: str, full_name: str) -> bool: ...
