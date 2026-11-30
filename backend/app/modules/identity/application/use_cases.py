import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import bcrypt

from app.core.config import settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    hash_password,
    verify_password,
)
from app.modules.identity.application.dtos import (
    AuthTokensDTO,
    ChangePasswordCommand,
    LoginCommand,
    RefreshTokenCommand,
    RequestPasswordResetCommand,
    ResetPasswordCommand,
    StartRegisterCommand,
    UserDTO,
    VerifyRegisterOtpCommand,
)
from app.modules.identity.application.interfaces import (
    IEmailGateway,
    IEmailOtpRepository,
    IRefreshSessionRepository,
    IUserRepository,
)
from app.modules.identity.domain.entities import EmailOtp, RefreshSession, User
from app.modules.identity.domain.exceptions import (
    AccountSuspendedException,
    InvalidCredentialsException,
    InvalidOtpException,
    InvalidTokenException,
    TokenReuseDetectedException,
    UserAlreadyExistsException,
)
from app.modules.identity.domain.rules import (
    EMAIL_REGEX,
    generate_six_digit_otp,
    normalize_email,
    validate_password_strength,
)


class StartRegisterUseCase:
    def __init__(
        self,
        user_repo: IUserRepository,
        otp_repo: IEmailOtpRepository,
        email_gateway: IEmailGateway,
    ):
        self.user_repo = user_repo
        self.otp_repo = otp_repo
        self.email_gateway = email_gateway

    async def execute(self, cmd: StartRegisterCommand) -> dict:
        email = normalize_email(cmd.email)
        if not EMAIL_REGEX.match(email):
            raise InvalidCredentialsException("Please provide a valid email address.")

        if cmd.password != cmd.confirm_password:
            raise InvalidCredentialsException("Password confirmation does not match.")

        valid_pw, pw_errors = validate_password_strength(cmd.password)
        if not valid_pw:
            raise InvalidCredentialsException("; ".join(pw_errors))

        existing = await self.user_repo.get_by_email(email)
        if existing:
            raise UserAlreadyExistsException(email)

        # Generate 6-digit OTP
        code = generate_six_digit_otp()
        code_hash = hashlib.sha256(code.encode("utf-8")).hexdigest()
        expires_at = datetime.now(UTC) + timedelta(minutes=10)

        otp = EmailOtp(
            id="",
            email=email,
            otp_hash=code_hash,
            purpose="register",
            metadata={
                "fullName": cmd.full_name,
                "role": cmd.role,
                "password": cmd.password,
                "organizationId": cmd.organization_id or "",
                "rememberMe": cmd.remember_me,
            },
            expires_at=expires_at,
        )
        await self.otp_repo.create(otp)
        await self.email_gateway.send_otp(email, code, cmd.full_name)

        return {
            "email": email,
            "message": "Verification code sent to your email.",
            "expiresInMinutes": 10,
        }


class VerifyRegisterOtpUseCase:
    def __init__(
        self,
        user_repo: IUserRepository,
        otp_repo: IEmailOtpRepository,
        session_repo: IRefreshSessionRepository,
    ):
        self.user_repo = user_repo
        self.otp_repo = otp_repo
        self.session_repo = session_repo

    async def execute(self, cmd: VerifyRegisterOtpCommand) -> AuthTokensDTO:
        email = normalize_email(cmd.email)

        # Atomic find-and-delete consumption: guarantees exactly one concurrent attempt succeeds
        consumed_otp = await self.otp_repo.consume_valid_otp(email, cmd.otp, purpose="register")

        if not consumed_otp:
            # Atomic consumption failed (either wrong code, expired, or exhausted).
            # Atomically increment failed attempts using MongoDB $inc
            new_attempts = await self.otp_repo.record_failed_attempt(
                email, purpose="register", max_attempts=5
            )

            if new_attempts is None:
                # Either no OTP exists, or expired, or already reached/exceeded max attempts
                latest = await self.otp_repo.get_latest_usable(email, purpose="register")
                if latest and latest.attempts >= latest.max_attempts:
                    raise InvalidOtpException(
                        "Maximum verification attempts exceeded. Please request a new code."
                    )
                raise InvalidOtpException(
                    "Verification code is expired or invalid. Please request a new one."
                )

            if new_attempts >= 5:
                raise InvalidOtpException(
                    "Maximum verification attempts exceeded. Please request a new code."
                )

            raise InvalidOtpException("Invalid verification code.")

        existing = await self.user_repo.get_by_email(email)
        if existing:
            raise UserAlreadyExistsException(email)

        meta = consumed_otp.metadata or {}
        if meta.get("passwordHash"):
            hashed_password = str(meta["passwordHash"])
        elif meta.get("password_hash"):
            hashed_password = str(meta["password_hash"])
        else:
            raw_password = meta.get("password") or "DefaultSecure123!"
            hashed_password = hash_password(raw_password)

        new_user = User(
            id="",
            email=email,
            password_hash=hashed_password,
            full_name=meta.get("fullName", "Student"),
            role=meta.get("role", "student"),
            organization_id=meta.get("organizationId") or None,
            is_active=True,
        )
        saved_user = await self.user_repo.create(new_user)

        # Issue tokens & session
        access_token = create_access_token(
            user_id=saved_user.id,
            email=saved_user.email,
            role=saved_user.role,
            organization_id=saved_user.organization_id,
            remember_me=cmd.remember_me,
        )
        refresh_token = create_refresh_token(
            user_id=saved_user.id,
            email=saved_user.email,
            role=saved_user.role,
            remember_me=cmd.remember_me,
        )

        family_id = str(uuid.uuid4())
        refresh_hash = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()
        expires_at = datetime.now(UTC) + timedelta(
            days=settings.JWT_REFRESH_EXPIRES_DAYS if cmd.remember_me else 1
        )

        session = RefreshSession(
            id="",
            user_id=saved_user.id,
            session_family_id=family_id,
            current_token_hash=refresh_hash,
            expires_at=expires_at,
        )
        await self.session_repo.create(session)

        return AuthTokensDTO(
            access_token=access_token,
            refresh_token=refresh_token,
            remember_me=cmd.remember_me,
            user=UserDTO(
                id=saved_user.id,
                email=saved_user.email,
                fullName=saved_user.full_name,
                role=saved_user.role,
                organization=saved_user.organization_name or "",
                organizationId=saved_user.organization_id or "",
                organizationName=saved_user.organization_name or "",
                createdAt=saved_user.created_at,
            ),
        )


class LoginUseCase:
    def __init__(
        self,
        user_repo: IUserRepository,
        session_repo: IRefreshSessionRepository,
    ):
        self.user_repo = user_repo
        self.session_repo = session_repo

    async def execute(self, cmd: LoginCommand) -> AuthTokensDTO:
        email = normalize_email(cmd.email)
        user = await self.user_repo.get_by_email(email)

        if not user:
            raise InvalidCredentialsException("Invalid email or password.")

        if user.is_suspended():
            raise AccountSuspendedException()

        is_valid = verify_password(cmd.password, user.password_hash)
        if not is_valid:
            raise InvalidCredentialsException("Invalid email or password.")

        # Safe transparent upgrade: If user verified via legacy bcrypt, re-hash with Argon2id!
        if user.requires_password_upgrade():
            new_hash = hash_password(cmd.password)
            await self.user_repo.update_password(user.id, new_hash)
            user.password_hash = new_hash

        # Create tokens
        access_token = create_access_token(
            user_id=user.id,
            email=user.email,
            role=user.role,
            organization_id=user.organization_id,
            remember_me=cmd.remember_me,
        )
        refresh_token = create_refresh_token(
            user_id=user.id,
            email=user.email,
            role=user.role,
            remember_me=cmd.remember_me,
        )

        # Create session with unique family ID
        family_id = str(uuid.uuid4())
        refresh_hash = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()
        expires_at = datetime.now(UTC) + timedelta(
            days=settings.JWT_REFRESH_EXPIRES_DAYS if cmd.remember_me else 1
        )

        session = RefreshSession(
            id="",
            user_id=user.id,
            session_family_id=family_id,
            current_token_hash=refresh_hash,
            expires_at=expires_at,
            user_agent=cmd.user_agent,
            ip_address=cmd.ip_address,
        )
        await self.session_repo.create(session)

        return AuthTokensDTO(
            access_token=access_token,
            refresh_token=refresh_token,
            remember_me=cmd.remember_me,
            user=UserDTO(
                id=user.id,
                email=user.email,
                fullName=user.full_name,
                role=user.role,
                organization=user.organization_name or "",
                organizationId=user.organization_id or "",
                organizationName=user.organization_name or "",
                createdAt=user.created_at,
            ),
        )


class RefreshTokenUseCase:
    def __init__(
        self,
        user_repo: IUserRepository,
        session_repo: IRefreshSessionRepository,
    ):
        self.user_repo = user_repo
        self.session_repo = session_repo

    async def execute(self, cmd: RefreshTokenCommand) -> AuthTokensDTO:
        if not cmd.refresh_token:
            raise InvalidTokenException("Refresh token is missing.")

        payload = decode_refresh_token(cmd.refresh_token)
        user_id = payload.get("sub")
        remember_me = payload.get("rmb", True)

        token_hash = hashlib.sha256(cmd.refresh_token.encode("utf-8")).hexdigest()
        session = await self.session_repo.get_by_token_hash(token_hash)

        if not session:
            # Fallback for legacy Express sessions:
            # If token does not exist in refresh_sessions, check if user exists and has refreshTokenHash in users collection
            user = await self.user_repo.get_by_id(user_id) if user_id else None
            if not user or user.is_suspended() or not user.legacy_refresh_token_hash:
                raise InvalidTokenException("Session is invalid or expired.")

            try:
                is_valid = bcrypt.checkpw(
                    cmd.refresh_token.encode("utf-8")[:72],
                    user.legacy_refresh_token_hash.encode("utf-8"),
                )
            except Exception:
                is_valid = False

            if not is_valid:
                raise InvalidTokenException("Session is invalid or expired.")

            # Generate new rotated tokens
            new_access_token = create_access_token(
                user_id=user.id,
                email=user.email,
                role=user.role,
                organization_id=user.organization_id,
                remember_me=remember_me,
            )
            new_refresh_token = create_refresh_token(
                user_id=user.id,
                email=user.email,
                role=user.role,
                remember_me=remember_me,
            )

            # Update Express users.refreshTokenHash with new bcrypt hash
            new_bcrypt_hash = bcrypt.hashpw(
                new_refresh_token.encode("utf-8")[:72],
                bcrypt.gensalt(10),
            ).decode("utf-8")
            await self.user_repo.update_legacy_refresh_token_hash(user.id, new_bcrypt_hash)

            # Also onboard into FastAPI refresh_sessions table
            new_hash = hashlib.sha256(new_refresh_token.encode("utf-8")).hexdigest()
            new_expires_at = datetime.now(UTC) + timedelta(
                days=settings.JWT_REFRESH_EXPIRES_DAYS if remember_me else 1
            )
            family_id = str(uuid.uuid4())
            new_session = RefreshSession(
                id="",
                user_id=user.id,
                session_family_id=family_id,
                current_token_hash=new_hash,
                previous_token_hashes=[token_hash],
                expires_at=new_expires_at,
            )
            await self.session_repo.create(new_session)

            return AuthTokensDTO(
                access_token=new_access_token,
                refresh_token=new_refresh_token,
                remember_me=remember_me,
                user=UserDTO(
                    id=user.id,
                    email=user.email,
                    fullName=user.full_name,
                    role=user.role,
                    organization=user.organization_name or "",
                    organizationId=user.organization_id or "",
                    organizationName=user.organization_name or "",
                    createdAt=user.created_at,
                ),
            )

        # Check for token reuse / replay attack!
        status = session.verify_token(cmd.refresh_token)
        if status == "reused":
            # REUSE DETECTED: Revoke entire session family!
            await self.session_repo.revoke_family(
                session.session_family_id, reason="token_reuse_detected"
            )
            raise TokenReuseDetectedException()

        if status != "valid" or not session.is_active():
            raise InvalidTokenException("Session is revoked or expired.")

        user = await self.user_repo.get_by_id(user_id)
        if not user or user.is_suspended():
            await self.session_repo.revoke_family(
                session.session_family_id, reason="user_suspended"
            )
            raise AccountSuspendedException()

        # Generate new rotated tokens
        new_access_token = create_access_token(
            user_id=user.id,
            email=user.email,
            role=user.role,
            organization_id=user.organization_id,
            remember_me=remember_me,
        )
        new_refresh_token = create_refresh_token(
            user_id=user.id,
            email=user.email,
            role=user.role,
            remember_me=remember_me,
        )

        new_hash = hashlib.sha256(new_refresh_token.encode("utf-8")).hexdigest()
        new_expires_at = datetime.now(UTC) + timedelta(
            days=settings.JWT_REFRESH_EXPIRES_DAYS if remember_me else 1
        )

        # Atomic compare-and-set rotation:
        rotated = await self.session_repo.rotate_session(
            session_id=session.id,
            expected_token_hash=token_hash,
            new_token_hash=new_hash,
            new_expires_at=new_expires_at,
        )
        if not rotated:
            # The session was revoked, expired, or rotated concurrently!
            # Under fail-closed policy, do not issue the generated refresh token.
            raise InvalidTokenException("Session is revoked or expired.")

        session.rotate(new_token_hash=new_hash, new_expires_at=new_expires_at)

        return AuthTokensDTO(
            access_token=new_access_token,
            refresh_token=new_refresh_token,
            remember_me=remember_me,
            user=UserDTO(
                id=user.id,
                email=user.email,
                fullName=user.full_name,
                role=user.role,
                organization=user.organization_name or "",
                organizationId=user.organization_id or "",
                organizationName=user.organization_name or "",
                createdAt=user.created_at,
            ),
        )


class LogoutUseCase:
    def __init__(
        self,
        session_repo: IRefreshSessionRepository,
        user_repo: IUserRepository | None = None,
    ):
        self.session_repo = session_repo
        self.user_repo = user_repo

    async def execute(self, refresh_token: str | None) -> bool:
        if not refresh_token:
            return True

        user_id: str | None = None
        try:
            payload = decode_refresh_token(refresh_token)
            user_id = payload.get("sub")
        except Exception:
            pass

        token_hash = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()
        session = await self.session_repo.get_by_token_hash(token_hash)
        if session:
            await self.session_repo.revoke_session(session.id, reason="logout")
            if not user_id:
                user_id = session.user_id

        # Cross-backend invalidation: clear legacy Express refreshTokenHash on user document
        if user_id and self.user_repo:
            try:
                await self.user_repo.update_legacy_refresh_token_hash(user_id, "")
            except Exception:
                pass

        return True


class RequestPasswordResetUseCase:
    def __init__(
        self,
        user_repo: IUserRepository,
        email_gateway: IEmailGateway,
    ):
        self.user_repo = user_repo
        self.email_gateway = email_gateway

    async def execute(self, cmd: RequestPasswordResetCommand, origin: str) -> dict:
        email = normalize_email(cmd.email)
        user = await self.user_repo.get_by_email(email)

        # Security invariant: Never reveal whether email exists; return identical response
        if not user or user.is_suspended():
            return {
                "message": (
                    "If this email is registered, you will receive password reset instructions."
                ),
            }

        # Generate 32-byte crypto token
        raw_token = secrets.token_hex(32)
        token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        expires_at = datetime.now(UTC) + timedelta(minutes=30)

        user.reset_password_token_hash = token_hash
        user.reset_password_expires_at = expires_at
        await self.user_repo.update(user)

        client_origin = origin.rstrip("/") if origin else "http://localhost:5173"
        path = "/teachers/reset-password" if user.role == "teacher" else "/student/reset-password"
        reset_url = f"{client_origin}{path}?token={raw_token}"

        await self.email_gateway.send_password_reset(user.email, reset_url, user.full_name)
        return {
            "message": "If this email is registered, you will receive password reset instructions.",
        }


class ResetPasswordUseCase:
    def __init__(
        self,
        user_repo: IUserRepository,
        session_repo: IRefreshSessionRepository,
    ):
        self.user_repo = user_repo
        self.session_repo = session_repo

    async def execute(self, cmd: ResetPasswordCommand) -> bool:
        if cmd.password != cmd.confirm_password:
            raise InvalidCredentialsException("Password confirmation does not match.")

        valid_pw, pw_errors = validate_password_strength(cmd.password)
        if not valid_pw:
            raise InvalidCredentialsException("; ".join(pw_errors))

        token_hash = hashlib.sha256(cmd.token.strip().encode("utf-8")).hexdigest()
        now = datetime.now(UTC)

        # Find user with matching hash and unexpired token
        user_doc = await self.user_repo.collection.find_one(
            {
                "$and": [
                    {
                        "$or": [
                            {"resetPasswordTokenHash": token_hash},
                            {"reset_password_token_hash": token_hash},
                        ]
                    },
                    {
                        "$or": [
                            {"resetPasswordExpiresAt": {"$gt": now}},
                            {"reset_password_expires_at": {"$gt": now}},
                        ]
                    },
                ]
            }
        )
        if not user_doc:
            raise InvalidTokenException("Password reset link is invalid or has expired.")

        user_id = str(user_doc["_id"])
        new_hash = hash_password(cmd.password)
        await self.user_repo.update_password(user_id, new_hash)

        # Revoke all existing sessions for this user on password reset!
        await self.session_repo.revoke_all_user_sessions(user_id, reason="password_reset")
        return True


class ChangePasswordUseCase:
    def __init__(
        self,
        user_repo: IUserRepository,
        session_repo: IRefreshSessionRepository,
    ):
        self.user_repo = user_repo
        self.session_repo = session_repo

    async def execute(self, cmd: ChangePasswordCommand) -> bool:
        if cmd.new_password != cmd.confirm_password:
            raise InvalidCredentialsException("Password confirmation does not match.")

        valid_pw, pw_errors = validate_password_strength(cmd.new_password)
        if not valid_pw:
            raise InvalidCredentialsException("; ".join(pw_errors))

        user = await self.user_repo.get_by_id(cmd.user_id)
        if not user:
            raise InvalidCredentialsException("User not found.")

        is_valid = verify_password(cmd.current_password, user.password_hash)
        if not is_valid:
            raise InvalidCredentialsException("Current password is incorrect.")

        new_hash = hash_password(cmd.new_password)
        await self.user_repo.update_password(user.id, new_hash)

        # Revoke existing sessions to secure the account
        await self.session_repo.revoke_all_user_sessions(user.id, reason="password_change")
        return True
