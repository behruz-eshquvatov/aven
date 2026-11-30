import hashlib
import re
import secrets

from app.core.exceptions import ValidationException


def normalize_organization_name(value: str) -> str:
    """Normalize organization name by collapsing consecutive whitespace."""
    if not value:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def validate_organization_name(name: str) -> str:
    cleaned = normalize_organization_name(name)
    if not cleaned:
        raise ValidationException("Organization name cannot be empty.")
    if len(cleaned) < 2:
        raise ValidationException("Organization name must be at least 2 characters.")
    if len(cleaned) > 120:
        raise ValidationException("Organization name cannot exceed 120 characters.")
    return cleaned


def generate_invitation_token() -> tuple[str, str]:
    """Generates a secure invitation token and its SHA-256 storage hash."""
    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    return raw_token, token_hash


def hash_invitation_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
