from collections.abc import Callable
from typing import Any

from bson import ObjectId
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import settings
from app.core.exceptions import (
    AuthenticationException,
    PermissionDeniedException,
    TenantViolationException,
)
from app.core.security import decode_access_token
from app.infrastructure.database import db_manager
from app.infrastructure.redis import redis_manager

security_bearer = HTTPBearer(auto_error=False)


def _to_object_id_or_str(val: str) -> Any:
    if ObjectId.is_valid(val):
        return ObjectId(val)
    return val


class AuthenticatedUser(BaseModel):
    id: str
    email: str
    role: str
    organization_id: str | None = None
    remember_me: bool = True


async def get_db() -> AsyncDatabase:
    """Dependency provider returning active AsyncDatabase."""
    return db_manager.get_database()


async def get_redis_client():
    """Dependency provider returning active Redis client or None."""
    return redis_manager.client if redis_manager.is_connected else None


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security_bearer),
    db: AsyncDatabase = Depends(get_db),
) -> AuthenticatedUser:
    """Validate Bearer JWT and return AuthenticatedUser context."""
    if not credentials or not credentials.credentials:
        raise AuthenticationException("Authorization token is missing.")

    payload = decode_access_token(credentials.credentials)
    user_id = payload.get("sub")
    email = payload.get("email")
    role = payload.get("role")

    if not user_id or not email or not role:
        raise AuthenticationException("Malformed token payload.")

    query_id = _to_object_id_or_str(user_id)
    user_doc = await db["users"].find_one({"_id": query_id})
    organization_id = payload.get("org_id") or None

    is_production = settings.ENVIRONMENT.lower() in ("production", "prod")

    if is_production:
        if not ObjectId.is_valid(user_id):
            raise AuthenticationException("Malformed token subject.")
        if not user_doc:
            raise AuthenticationException("User not found or deleted.")

    if user_doc:
        is_active = bool(
            user_doc.get("isActive", True)
            if "isActive" in user_doc
            else user_doc.get("is_active", True)
        )
        if not is_active:
            raise AuthenticationException("User account is disabled.")

        # Resolve trusted role and organization from MongoDB record
        role = user_doc.get("role", role)
        email = user_doc.get("email", email)
        if not organization_id:
            if user_doc.get("organizationId"):
                organization_id = str(user_doc["organizationId"])
            elif user_doc.get("organization_id"):
                organization_id = str(user_doc["organization_id"])
    elif ObjectId.is_valid(user_id):
        raise AuthenticationException("User not found or deleted.")

    return AuthenticatedUser(
        id=user_id,
        email=email,
        role=role,
        organization_id=organization_id,
        remember_me=payload.get("rmb", True),
    )


async def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security_bearer),
    db: AsyncDatabase = Depends(get_db),
) -> AuthenticatedUser | None:
    """Return AuthenticatedUser if token present, else None."""
    if not credentials or not credentials.credentials:
        return None

    try:
        return await get_current_user(credentials, db=db)
    except AuthenticationException:
        return None


async def get_catalog_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security_bearer),
    db: AsyncDatabase = Depends(get_db),
) -> AuthenticatedUser | None:
    """Allow public catalog access and ask expired sessions to refresh their credentials."""
    if not credentials or not credentials.credentials:
        return None
    return await get_current_user(credentials, db=db)


def require_roles(*allowed_roles: str) -> Callable:
    """Factory creating dependency that enforces user role boundaries."""

    async def role_checker(
        current_user: AuthenticatedUser = Depends(get_current_user),
    ) -> AuthenticatedUser:
        if current_user.role not in allowed_roles:
            raise PermissionDeniedException(
                f"Role '{current_user.role}' is not authorized for this resource."
            )
        return current_user

    return role_checker


async def require_persisted_platform_admin(
    user: AuthenticatedUser = Depends(require_roles("platform_admin")),
    db: AsyncDatabase = Depends(get_db),
) -> None:
    account = await db["users"].find_one(
        {"_id": _to_object_id_or_str(user.id), "role": "platform_admin"}, {"_id": 1}
    )
    if account is None:
        raise PermissionDeniedException("A platform administrator account is required.")


async def require_tenant_context(
    organization_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> AuthenticatedUser:
    """Verify that the user's organization matches the requested resource tenant."""
    if current_user.role == "platform_admin":
        return current_user

    if not current_user.organization_id or current_user.organization_id != organization_id:
        raise TenantViolationException(f"User does not belong to organization '{organization_id}'.")

    return current_user
