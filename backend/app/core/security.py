import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

import bcrypt
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.core.config import settings
from app.core.exceptions import AuthenticationException

# Initialize Argon2id password hasher with secure work factors
_ph = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # 64 MB
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


def hash_password(password: str) -> str:
    """Hash password using Argon2id."""
    return _ph.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify password against Argon2id hash or legacy Bcrypt ($2a$, $2b$, $2y$) hash.
    """
    if not hashed_password or not plain_password:
        return False

    # Check for legacy bcrypt hash format
    if hashed_password.startswith(("$2a$", "$2b$", "$2y$")):
        try:
            return bcrypt.checkpw(
                plain_password.encode("utf-8"),
                hashed_password.encode("utf-8"),
            )
        except Exception:
            return False

    # Default Argon2id verification
    try:
        return _ph.verify(hashed_password, plain_password)
    except VerifyMismatchError:
        return False
    except Exception:
        return False


def create_access_token(
    user_id: str,
    email: str,
    role: str,
    organization_id: str | None = None,
    remember_me: bool = True,
) -> str:
    """Generate short-lived signed JWT access token."""
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=settings.JWT_ACCESS_EXPIRES_MINUTES)

    payload: dict[str, Any] = {
        "jti": secrets.token_hex(16),
        "sub": user_id,
        "email": email.lower().strip(),
        "role": role,
        "org_id": organization_id or "",
        "rmb": remember_me,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "type": "access",
    }

    return jwt.encode(payload, settings.JWT_ACCESS_SECRET, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(
    user_id: str,
    email: str,
    role: str,
    remember_me: bool = True,
) -> str:
    """Generate signed JWT refresh token."""
    now = datetime.now(UTC)
    days = settings.JWT_REFRESH_EXPIRES_DAYS if remember_me else 1
    hours = 0 if remember_me else settings.JWT_REFRESH_EXPIRES_HOURS_SESSION
    expires_at = now + timedelta(days=days, hours=hours)

    payload: dict[str, Any] = {
        "jti": secrets.token_hex(16),
        "sub": user_id,
        "email": email.lower().strip(),
        "role": role,
        "rmb": remember_me,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "type": "refresh",
    }

    return jwt.encode(payload, settings.JWT_REFRESH_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    """
    Verify and decode JWT access token.
    Supports both modern FastAPI tokens (type: 'access') and legacy Express tokens
    (under AUTH_ALLOW_LEGACY_TOKENS policy).
    """
    decode_kwargs: dict[str, Any] = {
        "algorithms": [settings.JWT_ALGORITHM],
    }
    if settings.JWT_ISSUER:
        decode_kwargs["issuer"] = settings.JWT_ISSUER
    if settings.JWT_AUDIENCE:
        decode_kwargs["audience"] = settings.JWT_AUDIENCE

    try:
        payload = jwt.decode(
            token,
            settings.JWT_ACCESS_SECRET,
            **decode_kwargs,
        )
        token_type = payload.get("type")
        if token_type == "access":
            return payload

        # Legacy Express token compatibility policy
        if token_type is None:
            if not settings.AUTH_ALLOW_LEGACY_TOKENS:
                raise AuthenticationException("Legacy access tokens have been retired.")

            sub = payload.get("sub")
            email = payload.get("email")
            role = payload.get("role")
            if (
                not sub
                or not email
                or not role
                or role not in ("student", "teacher", "platform_admin")
            ):
                raise AuthenticationException("Legacy token missing required identity claims.")

            payload["type"] = "access"
            payload["is_legacy"] = True
            return payload

        # Reject any other explicit token type (e.g. 'refresh')
        raise AuthenticationException("Invalid token type.")
    except jwt.ExpiredSignatureError as err:
        raise AuthenticationException("Access token has expired.") from err
    except jwt.InvalidTokenError as err:
        raise AuthenticationException(f"Invalid access token: {err}") from err


def decode_refresh_token(token: str) -> dict[str, Any]:
    """
    Verify and decode JWT refresh token.
    Supports both modern tokens (type: 'refresh') and legacy Express refresh tokens.
    """
    decode_kwargs: dict[str, Any] = {
        "algorithms": [settings.JWT_ALGORITHM],
    }
    if settings.JWT_ISSUER:
        decode_kwargs["issuer"] = settings.JWT_ISSUER
    if settings.JWT_AUDIENCE:
        decode_kwargs["audience"] = settings.JWT_AUDIENCE

    try:
        payload = jwt.decode(
            token,
            settings.JWT_REFRESH_SECRET,
            **decode_kwargs,
        )
        token_type = payload.get("type")
        if token_type == "refresh":
            return payload

        # Legacy Express refresh token compatibility policy
        if token_type is None:
            if not settings.AUTH_ALLOW_LEGACY_TOKENS:
                raise AuthenticationException("Legacy refresh tokens have been retired.")

            sub = payload.get("sub")
            if not sub:
                raise AuthenticationException("Legacy refresh token missing identity claim.")

            payload["type"] = "refresh"
            payload["is_legacy"] = True
            return payload

        raise AuthenticationException("Invalid token type.")
    except jwt.ExpiredSignatureError as err:
        raise AuthenticationException("Refresh token has expired.") from err
    except jwt.InvalidTokenError as err:
        raise AuthenticationException(f"Invalid refresh token: {err}") from err
