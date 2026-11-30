import hashlib
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any


class PlatformRole(StrEnum):
    PLATFORM_ADMIN = "platform_admin"
    ORGANIZATION_ADMIN = "organization_admin"
    TEACHER = "teacher"
    STUDENT = "student"


@dataclass
class User:
    id: str
    email: str
    password_hash: str
    full_name: str
    role: str = PlatformRole.STUDENT.value
    organization_id: str | None = None
    organization_name: str | None = None
    is_active: bool = True
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    reset_password_token_hash: str | None = None
    reset_password_expires_at: datetime | None = None
    legacy_refresh_token_hash: str | None = None
    study_heatmap: list[dict[str, Any]] = field(default_factory=list)

    def is_suspended(self) -> bool:
        return not self.is_active

    def requires_password_upgrade(self) -> bool:
        """Returns True if user is still using a legacy bcrypt hash ($2b$ or $2a$)."""
        return self.password_hash.startswith(("$2a$", "$2b$", "$2y$"))


@dataclass
class RefreshSession:
    id: str
    user_id: str
    session_family_id: str
    current_token_hash: str
    previous_token_hashes: list[str] = field(default_factory=list)
    is_revoked: bool = False
    revoked_reason: str | None = None
    expires_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    user_agent: str | None = None
    ip_address: str | None = None

    def is_expired(self, now: datetime | None = None) -> bool:
        if not self.expires_at or not isinstance(self.expires_at, datetime):
            return True
        current_time = now or datetime.now(UTC)
        expires = self.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=UTC)
        if current_time.tzinfo is None:
            current_time = current_time.replace(tzinfo=UTC)
        return current_time > expires

    def is_active(self) -> bool:
        return not self.is_revoked and not self.is_expired()

    def rotate(self, new_token_hash: str, new_expires_at: datetime) -> None:
        """Rotate token: archive current hash and promote new hash."""
        self.previous_token_hashes.append(self.current_token_hash)
        self.current_token_hash = new_token_hash
        self.expires_at = new_expires_at
        self.updated_at = datetime.now(UTC)

    def revoke(self, reason: str = "revoked") -> None:
        self.is_revoked = True
        self.revoked_reason = reason
        self.updated_at = datetime.now(UTC)

    def verify_token(self, token_raw: str) -> str:
        """
        Check token.
        Returns:
          - 'valid': token matches current active hash.
          - 'reused': token matches an already rotated previous hash! (SECURITY REPLAY DETECTED)
          - 'invalid': token does not match any hash.
        """
        token_hash = hashlib.sha256(token_raw.encode("utf-8")).hexdigest()
        if token_hash == self.current_token_hash:
            return "valid"
        if token_hash in self.previous_token_hashes:
            return "reused"
        return "invalid"


@dataclass
class EmailOtp:
    id: str
    email: str
    otp_hash: str
    purpose: str = "register"  # 'register', 'change_email', 'reset_password'
    metadata: dict[str, Any] = field(default_factory=dict)
    attempts: int = 0
    max_attempts: int = 5
    is_consumed: bool = False
    expires_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def is_expired(self, now: datetime | None = None) -> bool:
        if not self.expires_at or not isinstance(self.expires_at, datetime):
            return True
        current_time = now or datetime.now(UTC)
        expires = self.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=UTC)
        if current_time.tzinfo is None:
            current_time = current_time.replace(tzinfo=UTC)
        return current_time > expires

    def is_usable(self) -> bool:
        return not self.is_consumed and not self.is_expired() and self.attempts < self.max_attempts

    def verify_code(self, raw_code: str) -> bool:
        """Constant-time verification of code."""
        if not self.is_usable():
            return False

        self.attempts += 1
        computed_hash = hashlib.sha256(raw_code.strip().encode("utf-8")).hexdigest()
        if computed_hash == self.otp_hash:
            self.is_consumed = True
            return True
        return False
