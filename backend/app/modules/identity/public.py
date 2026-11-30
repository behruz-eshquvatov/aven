import hashlib
from abc import ABC, abstractmethod
from datetime import UTC, datetime, timedelta
from typing import Any

from pydantic import BaseModel
from pymongo.asynchronous.database import AsyncDatabase

from app.core.security import verify_password
from app.modules.identity.application.dtos import ChangePasswordCommand, UserDTO
from app.modules.identity.application.use_cases import (
    EMAIL_REGEX,
    ChangePasswordUseCase,
    generate_six_digit_otp,
    normalize_email,
)
from app.modules.identity.domain.entities import EmailOtp, User
from app.modules.identity.domain.exceptions import (
    InvalidCredentialsException,
    InvalidOtpException,
    UserAlreadyExistsException,
)
from app.modules.identity.infrastructure.email_service import EmailService
from app.modules.identity.infrastructure.repositories import (
    PyMongoEmailOtpRepository,
    PyMongoRefreshSessionRepository,
    PyMongoUserRepository,
)


class StudentContact(BaseModel):
    id: str
    full_name: str
    email: str


def _student_contact(user: dict[str, Any]) -> StudentContact:
    return StudentContact(
        id=str(user["_id"]),
        full_name=str(user.get("fullName") or user.get("full_name") or ""),
        email=str(user.get("email") or ""),
    )


def _user_dto(user: User) -> UserDTO:
    return UserDTO(
        id=user.id,
        email=user.email,
        fullName=user.full_name,
        role=user.role,
        organization=user.organization_name or "",
        organizationId=user.organization_id or "",
        organizationName=user.organization_name or "",
        createdAt=user.created_at,
    )


class IIdentityService(ABC):
    @abstractmethod
    async def get_user_by_id(self, user_id: str) -> UserDTO | None: ...

    @abstractmethod
    async def get_user_by_email(self, email: str) -> UserDTO | None: ...


class IdentityService(IIdentityService):
    def __init__(self, db: AsyncDatabase):
        self.db = db
        self.user_repo = PyMongoUserRepository(db)

    async def get_study_heatmap_entries(self, student_id: str) -> list[dict[str, Any]]:
        return await self.user_repo.get_study_heatmap_entries(student_id)

    async def get_study_heatmap_snapshot(self, user_id: str) -> dict[str, Any] | None:
        return await self.user_repo.get_study_heatmap_snapshot(user_id)

    async def compare_and_set_study_heatmap(
        self,
        user_id: str,
        snapshot: dict[str, Any],
        entries: list[dict[str, Any]],
        *,
        receipts: list[dict[str, Any]] | None = None,
    ) -> bool:
        return await self.user_repo.compare_and_set_study_heatmap(
            user_id, snapshot, entries, receipts=receipts
        )

    async def list_classroom_students(
        self, student_ids: list[str], organization_id: str | None, *, active_only: bool = False
    ) -> list[StudentContact]:
        users = await self.user_repo.list_classroom_students(
            student_ids, organization_id, active_only=active_only
        )
        return [_student_contact(user) for user in users]

    async def search_active_students(
        self, organization_id: str | None, query: str, organization_member_ids: list[str]
    ) -> list[StudentContact]:
        users = await self.user_repo.search_active_students(
            organization_id, query, organization_member_ids
        )
        return [_student_contact(user) for user in users]

    async def get_user_by_id(self, user_id: str) -> UserDTO | None:
        user = await self.user_repo.get_by_id(user_id)
        return _user_dto(user) if user else None

    async def get_active_student_by_email(self, email: str) -> UserDTO | None:
        user = await self.user_repo.get_by_email(email)
        if not user or not user.is_active or user.role != "student":
            return None
        return _user_dto(user)

    async def get_user_by_email(self, email: str) -> UserDTO | None:
        user = await self.user_repo.get_by_email(email)
        return _user_dto(user) if user else None

    async def change_password(
        self,
        user_id: str,
        current_password: str,
        new_password: str,
        confirm_password: str,
    ) -> None:
        use_case = ChangePasswordUseCase(
            user_repo=self.user_repo,
            session_repo=PyMongoRefreshSessionRepository(self.db),
        )
        await use_case.execute(
            ChangePasswordCommand(
                user_id=user_id,
                current_password=current_password,
                new_password=new_password,
                confirm_password=confirm_password,
            )
        )

    async def request_email_change_otp(
        self,
        user_id: str,
        current_password: str,
        next_email: str,
    ) -> dict[str, Any]:
        normalized_next = normalize_email(next_email)
        if not normalized_next or not EMAIL_REGEX.match(normalized_next):
            raise InvalidCredentialsException("Please provide a valid email address.")

        user = await self.user_repo.get_by_id(user_id)
        if not user or not user.is_active:
            raise InvalidCredentialsException("User not found.")

        if not user.password_hash or not verify_password(current_password, user.password_hash):
            raise InvalidCredentialsException(
                "Incorrect current password. Re-authentication failed."
            )

        if normalized_next == normalize_email(user.email):
            raise InvalidCredentialsException("New email must be different from current email.")

        existing = await self.user_repo.get_by_email(normalized_next)
        if existing and existing.id != user.id:
            raise UserAlreadyExistsException(normalized_next)

        code = generate_six_digit_otp()
        code_hash = hashlib.sha256(code.encode("utf-8")).hexdigest()
        expires_at = datetime.now(UTC) + timedelta(minutes=10)

        otp_repo = PyMongoEmailOtpRepository(self.db)
        await otp_repo.create(
            EmailOtp(
                id="",
                email=normalized_next,
                otp_hash=code_hash,
                purpose="email_change",
                metadata={"userId": user.id},
                expires_at=expires_at,
            )
        )
        email_service = EmailService()
        await email_service.send_otp(normalized_next, code, user.full_name)
        return {
            "message": "Verification code sent to your new email address.",
            "nextEmail": normalized_next,
            "expiresInMinutes": 10,
        }

    async def verify_email_change_otp(
        self,
        user_id: str,
        next_email: str,
        code: str,
    ) -> UserDTO:
        normalized_next = normalize_email(next_email)
        if not normalized_next or not code.strip():
            raise InvalidOtpException("Provide new email and 6-digit verification code.")

        user = await self.user_repo.get_by_id(user_id)
        if not user or not user.is_active:
            raise InvalidCredentialsException("User not found.")

        otp_repo = PyMongoEmailOtpRepository(self.db)
        consumed = await otp_repo.consume_valid_otp(
            email=normalized_next,
            raw_code=code.strip(),
            purpose="email_change",
        )
        if not consumed:
            await otp_repo.record_failed_attempt(
                email=normalized_next,
                purpose="email_change",
            )
            raise InvalidOtpException("Invalid or expired verification code.")

        if str((consumed.metadata or {}).get("userId") or "") != user.id:
            raise InvalidOtpException("Verification code does not match this account.")

        conflict = await self.user_repo.get_by_email(normalized_next)
        if conflict and conflict.id != user.id:
            raise UserAlreadyExistsException(normalized_next)

        user.email = normalized_next
        updated = await self.user_repo.update(user)
        return _user_dto(updated)
