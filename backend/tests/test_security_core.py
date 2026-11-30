import pytest

from app.core.exceptions import AuthenticationException
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
    decode_refresh_token,
    hash_password,
    verify_password,
)


def test_argon2id_password_hashing():
    password = "SecurePassword123!"
    hashed = hash_password(password)

    assert hashed.startswith("$argon2id$")
    assert verify_password(password, hashed) is True
    assert verify_password("WrongPassword123!", hashed) is False


def test_legacy_bcrypt_backward_compatibility():
    # Real hash generated via standard bcrypt work factor 12
    # Password: "TestPassword123!"
    import bcrypt

    plain = "TestPassword123!"
    legacy_bcrypt_hash = bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt(10)).decode("utf-8")

    assert legacy_bcrypt_hash.startswith("$2b$")
    assert verify_password(plain, legacy_bcrypt_hash) is True
    assert verify_password("InvalidGuess", legacy_bcrypt_hash) is False


def test_access_token_lifecycle():
    user_id = "usr_672b12fa"
    email = "student@example.com"
    role = "student"
    org_id = "org_123"

    token = create_access_token(
        user_id=user_id,
        email=email,
        role=role,
        organization_id=org_id,
        remember_me=True,
    )

    payload = decode_access_token(token)
    assert payload["sub"] == user_id
    assert payload["email"] == email
    assert payload["role"] == role
    assert payload["org_id"] == org_id
    assert payload["type"] == "access"


def test_refresh_token_lifecycle():
    user_id = "usr_672b12fa"
    email = "student@example.com"
    role = "student"

    token = create_refresh_token(user_id=user_id, email=email, role=role, remember_me=True)

    payload = decode_refresh_token(token)
    assert payload["sub"] == user_id
    assert payload["type"] == "refresh"


def test_tampered_token_rejected():
    token = create_access_token("usr_1", "test@example.com", "student")
    tampered_token = token[:-5] + "abcde"

    with pytest.raises(AuthenticationException):
        decode_access_token(tampered_token)
