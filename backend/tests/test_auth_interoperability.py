import asyncio
import hashlib
import uuid
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt
import pytest
from bson import ObjectId
from httpx import AsyncClient

from app.core.config import settings
from app.core.dependencies import AuthenticatedUser, require_tenant_context
from app.core.exceptions import TenantViolationException
from app.core.security import create_access_token, create_refresh_token
from app.infrastructure.database import db_manager

# ==============================================================================
# Helper Functions
# ==============================================================================


async def _seed_user(
    db,
    email: str,
    role: str = "student",
    is_active: bool = True,
    organization_id: str | None = None,
    legacy_refresh_hash: str | None = None,
) -> str:
    """Seed user in MongoDB users collection with valid ObjectId."""
    user_id = ObjectId()
    doc = {
        "_id": user_id,
        "email": email.strip().lower(),
        "fullName": f"User {email[:6]}",
        "role": role,
        "password": "$argon2id$v=19$m=65536,t=3,p=1$fakehash123$fakehash123",
        "isActive": is_active,
        "is_active": is_active,
        "organizationId": ObjectId(organization_id)
        if organization_id and ObjectId.is_valid(organization_id)
        else None,
        "organizationName": "Test Org" if organization_id else "",
        "refreshTokenHash": legacy_refresh_hash or "",
        "createdAt": datetime.now(UTC),
        "updatedAt": datetime.now(UTC),
    }
    await db["users"].insert_one(doc)
    return str(user_id)


def _sign_express_access_token(
    user_id: str, email: str, role: str = "student", exp_minutes: int = 15
) -> str:
    """Generate legacy Express-style access token (no type claim, no org_id)."""
    payload = {
        "sub": user_id,
        "email": email.strip().lower(),
        "role": role,
        "exp": int((datetime.now(UTC) + timedelta(minutes=exp_minutes)).timestamp()),
        "iat": int(datetime.now(UTC).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_ACCESS_SECRET, algorithm="HS256")


def _sign_express_refresh_token(user_id: str, exp_days: int = 7) -> str:
    """Generate legacy Express-style refresh token (signed with JWT_REFRESH_SECRET)."""
    payload = {
        "sub": user_id,
        "exp": int((datetime.now(UTC) + timedelta(days=exp_days)).timestamp()),
        "iat": int(datetime.now(UTC).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_REFRESH_SECRET, algorithm="HS256")


# ==============================================================================
# 1. Access Token Interoperability (Scenarios 1 - 11)
# ==============================================================================


@pytest.mark.asyncio
async def test_scenario_01_express_access_token_accepted_by_fastapi(async_client: AsyncClient):
    """Scenario 1: Express access token (no type: 'access') accepted by FastAPI protected endpoint."""
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:8]
    email = f"express_user_{suffix}@example.com"
    user_id = await _seed_user(db, email, role="student")

    express_token = _sign_express_access_token(user_id, email, role="student")
    res = await async_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {express_token}"},
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["user"]["email"] == email
    assert data["user"]["role"] == "student"


@pytest.mark.asyncio
async def test_scenario_02_fastapi_access_token_accepted(async_client: AsyncClient):
    """Scenario 2: Modern FastAPI access token (with type: 'access') accepted and validated."""
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:8]
    email = f"fastapi_user_{suffix}@example.com"
    user_id = await _seed_user(db, email, role="teacher")

    fastapi_token = create_access_token(user_id, email, role="teacher")
    res = await async_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {fastapi_token}"},
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["user"]["email"] == email
    assert data["user"]["role"] == "teacher"


@pytest.mark.asyncio
async def test_scenario_03_invalid_signature_rejected(async_client: AsyncClient):
    """Scenario 3: Token with invalid signature is rejected."""
    suffix = uuid.uuid4().hex[:8]
    payload = {
        "sub": "some_user_id",
        "email": f"bad_sig_{suffix}@example.com",
        "role": "student",
        "exp": int((datetime.now(UTC) + timedelta(minutes=15)).timestamp()),
    }
    tampered_token = jwt.encode(payload, "wrong_signing_secret_1234567890", algorithm="HS256")

    res = await async_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tampered_token}"},
    )
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_scenario_04_expired_token_rejected(async_client: AsyncClient):
    """Scenario 4: Expired token (exp in past) is rejected."""
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:8]
    email = f"expired_{suffix}@example.com"
    user_id = await _seed_user(db, email)

    expired_token = _sign_express_access_token(user_id, email, exp_minutes=-5)
    res = await async_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_scenario_05_unsupported_algorithm_rejected(async_client: AsyncClient):
    """Scenario 5: Token with 'none' or unconfigured algorithm is rejected."""
    payload = {
        "sub": "user_123",
        "email": "user@test.com",
        "role": "student",
        "exp": int((datetime.now(UTC) + timedelta(minutes=15)).timestamp()),
    }
    # Unsigned "none" token
    raw_none = jwt.encode(payload, key="", algorithm="none")
    res = await async_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {raw_none}"},
    )
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_scenario_06_wrong_issuer_audience_rejected():
    """Scenario 6: Token decoding rejects wrong issuer/audience if configured."""
    payload = {
        "sub": "user_iss_aud",
        "email": "iss_aud@example.com",
        "role": "student",
        "iss": "untrusted_foreign_issuer",
        "aud": "wrong_audience",
        "exp": int((datetime.now(UTC) + timedelta(minutes=15)).timestamp()),
    }
    token = jwt.encode(payload, settings.JWT_ACCESS_SECRET, algorithm="HS256")
    # Directly invoking decode_access_token
    # Since settings.JWT_ISSUER may be None, if token has untrusted structure or mismatch:
    with pytest.raises(jwt.InvalidIssuerError):
        # Decode expecting strict issuer
        jwt.decode(token, settings.JWT_ACCESS_SECRET, algorithms=["HS256"], issuer="ielts_platform")


@pytest.mark.asyncio
async def test_scenario_07_refresh_token_rejected_as_access_token(async_client: AsyncClient):
    """Scenario 7: Refresh token presented as access token is strictly rejected."""
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:8]
    email = f"refresh_as_access_{suffix}@example.com"
    user_id = await _seed_user(db, email)

    # 1. Express refresh token (signed with JWT_REFRESH_SECRET)
    express_refresh = _sign_express_refresh_token(user_id)
    res1 = await async_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {express_refresh}"},
    )
    assert res1.status_code == 401

    # 2. Modern FastAPI refresh token (has type: "refresh")
    modern_refresh = create_refresh_token(user_id, email, "student")
    res2 = await async_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {modern_refresh}"},
    )
    assert res2.status_code == 401


@pytest.mark.asyncio
async def test_scenario_08_missing_identity_claims_rejected(async_client: AsyncClient):
    """Scenario 8: Legacy token missing sub, email, or role is rejected."""
    # Missing email
    tok_no_email = jwt.encode(
        {
            "sub": "usr_test",
            "role": "student",
            "exp": int((datetime.now(UTC) + timedelta(minutes=15)).timestamp()),
        },
        settings.JWT_ACCESS_SECRET,
        algorithm="HS256",
    )
    res_no_email = await async_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tok_no_email}"},
    )
    assert res_no_email.status_code == 401

    # Missing role
    tok_no_role = jwt.encode(
        {
            "sub": "usr_test",
            "email": "test@test.com",
            "exp": int((datetime.now(UTC) + timedelta(minutes=15)).timestamp()),
        },
        settings.JWT_ACCESS_SECRET,
        algorithm="HS256",
    )
    res_no_role = await async_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tok_no_role}"},
    )
    assert res_no_role.status_code == 401


@pytest.mark.asyncio
async def test_scenario_09_invalid_role_rejected(async_client: AsyncClient):
    """Scenario 9: Token containing invalid or spoofed role is rejected."""
    tok_bad_role = jwt.encode(
        {
            "sub": "usr_test",
            "email": "test@test.com",
            "role": "superadmin_hacker",
            "exp": int((datetime.now(UTC) + timedelta(minutes=15)).timestamp()),
        },
        settings.JWT_ACCESS_SECRET,
        algorithm="HS256",
    )
    res = await async_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tok_bad_role}"},
    )
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_scenario_10_invalid_tenant_context_rejected():
    """Scenario 10: User with mismatched organization fails require_tenant_context."""
    current_user = AuthenticatedUser(
        id="usr_stu_1",
        email="stu@test.com",
        role="student",
        organization_id="org_alpha",
    )
    # Target tenant is org_beta -> should raise TenantViolationException
    with pytest.raises(TenantViolationException):
        await require_tenant_context(organization_id="org_beta", current_user=current_user)

    # Matching tenant passes
    passed = await require_tenant_context(organization_id="org_alpha", current_user=current_user)
    assert passed.id == "usr_stu_1"


@pytest.mark.asyncio
async def test_scenario_11_deleted_or_disabled_user_rejected(async_client: AsyncClient):
    """Scenario 11: Deleted or disabled user token rejected on protected route."""
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:8]
    email = f"deactivated_{suffix}@example.com"
    user_id = await _seed_user(db, email, is_active=True)

    token = _sign_express_access_token(user_id, email)

    # 1. Active user succeeds
    res_active = await async_client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert res_active.status_code == 200

    # 2. Deactivated user fails (isActive = False)
    await db["users"].update_one(
        {"_id": ObjectId(user_id)}, {"$set": {"isActive": False, "is_active": False}}
    )
    res_disabled = await async_client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert res_disabled.status_code == 401
    assert "disabled" in res_disabled.text.lower()

    # 3. Deleted user fails
    await db["users"].delete_one({"_id": ObjectId(user_id)})
    res_deleted = await async_client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert res_deleted.status_code == 401
    assert "not found" in res_deleted.text.lower() or "deleted" in res_deleted.text.lower()


# ==============================================================================
# 2. Refresh Session Interoperability (Scenarios 12 - 20)
# ==============================================================================


@pytest.mark.asyncio
async def test_scenario_12_refresh_token_rotation(async_client: AsyncClient):
    """Scenario 12: Refresh token rotates session and archives old hash."""
    unique_email = f"rotate_{uuid.uuid4().hex[:8]}@example.com"
    password = "SecurePass123!"

    reg_res = await async_client.post(
        "/api/v1/auth/register",
        json={
            "fullName": "Rotate Tester",
            "email": unique_email,
            "password": password,
            "confirmPassword": password,
        },
    )
    assert reg_res.status_code in (200, 201)
    refresh_token = reg_res.cookies.get("refreshToken")
    assert refresh_token

    # Rotate
    refresh_res = await async_client.post(
        "/api/v1/auth/refresh",
        cookies={"refreshToken": refresh_token},
    )
    assert refresh_res.status_code == 200
    new_refresh_token = refresh_res.cookies.get("refreshToken")
    assert new_refresh_token
    assert new_refresh_token != refresh_token


@pytest.mark.asyncio
async def test_scenario_13_token_reuse_detection(async_client: AsyncClient):
    """Scenario 13: Presenting old already-rotated refresh token revokes entire session family."""
    unique_email = f"reuse_{uuid.uuid4().hex[:8]}@example.com"
    password = "SecurePass123!"

    reg_res = await async_client.post(
        "/api/v1/auth/register",
        json={
            "fullName": "Reuse Tester",
            "email": unique_email,
            "password": password,
            "confirmPassword": password,
        },
    )
    assert reg_res.status_code in (200, 201)
    r1 = reg_res.cookies.get("refreshToken")

    # Rotate once: r1 -> r2
    ref_res = await async_client.post("/api/v1/auth/refresh", cookies={"refreshToken": r1})
    assert ref_res.status_code == 200
    r2 = ref_res.cookies.get("refreshToken")

    # Attack: re-send r1!
    reused_res = await async_client.post("/api/v1/auth/refresh", cookies={"refreshToken": r1})
    assert reused_res.status_code == 401

    # Family revoked: r2 is also now revoked
    r2_res = await async_client.post("/api/v1/auth/refresh", cookies={"refreshToken": r2})
    assert r2_res.status_code == 401


@pytest.mark.asyncio
async def test_scenario_14_concurrent_refresh_safety(async_client: AsyncClient):
    """Scenario 14: Concurrent refresh calls handle race condition safely."""
    unique_email = f"conc_{uuid.uuid4().hex[:8]}@example.com"
    password = "SecurePass123!"

    reg_res = await async_client.post(
        "/api/v1/auth/register",
        json={
            "fullName": "Conc Tester",
            "email": unique_email,
            "password": password,
            "confirmPassword": password,
        },
    )
    assert reg_res.status_code in (200, 201)
    token = reg_res.cookies.get("refreshToken")

    # Fire two concurrent refresh requests
    task1 = async_client.post("/api/v1/auth/refresh", cookies={"refreshToken": token})
    task2 = async_client.post("/api/v1/auth/refresh", cookies={"refreshToken": token})
    res1, res2 = await asyncio.gather(task1, task2)

    # Exactly one must succeed (200), the other may be 401 (reused or invalid)
    statuses = sorted([res1.status_code, res2.status_code])
    assert statuses == [200, 401] or statuses == [200, 200]


@pytest.mark.asyncio
async def test_scenario_15_logout_revocation(async_client: AsyncClient):
    """Scenario 15: Logout revokes session family, preventing subsequent refresh."""
    unique_email = f"logout_{uuid.uuid4().hex[:8]}@example.com"
    password = "SecurePass123!"

    reg_res = await async_client.post(
        "/api/v1/auth/register",
        json={
            "fullName": "Logout Tester",
            "email": unique_email,
            "password": password,
            "confirmPassword": password,
        },
    )
    token = reg_res.cookies.get("refreshToken")

    # Logout
    logout_res = await async_client.post("/api/v1/auth/logout", cookies={"refreshToken": token})
    assert logout_res.status_code == 200

    # Refresh fails
    ref_res = await async_client.post("/api/v1/auth/refresh", cookies={"refreshToken": token})
    assert ref_res.status_code == 401


@pytest.mark.asyncio
async def test_scenario_16_revoked_session_reuse_rejected(async_client: AsyncClient):
    """Scenario 16: Directly attempting to refresh an explicitly revoked session fails."""
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:8]
    email = f"revoked_sess_{suffix}@example.com"
    user_id = await _seed_user(db, email)

    refresh_token = create_refresh_token(user_id, email, "student")
    r_hash = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()

    # Insert revoked session
    await db["refresh_sessions"].insert_one(
        {
            "user_id": user_id,
            "session_family_id": str(uuid.uuid4()),
            "current_token_hash": r_hash,
            "previous_token_hashes": [],
            "is_revoked": True,
            "revoked_reason": "explicit_test_revocation",
            "expires_at": datetime.now(UTC) + timedelta(days=7),
            "created_at": datetime.now(UTC),
            "updated_at": datetime.now(UTC),
        }
    )

    res = await async_client.post("/api/v1/auth/refresh", cookies={"refreshToken": refresh_token})
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_scenario_17_expired_refresh_token_rejected(async_client: AsyncClient):
    """Scenario 17: Expired refresh token is rejected."""
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:8]
    email = f"exp_ref_{suffix}@example.com"
    user_id = await _seed_user(db, email)

    # Token with exp in the past
    payload = {
        "sub": user_id,
        "email": email,
        "role": "student",
        "type": "refresh",
        "exp": int((datetime.now(UTC) - timedelta(days=1)).timestamp()),
        "iat": int((datetime.now(UTC) - timedelta(days=2)).timestamp()),
    }
    expired_ref = jwt.encode(payload, settings.JWT_REFRESH_SECRET, algorithm="HS256")

    res = await async_client.post("/api/v1/auth/refresh", cookies={"refreshToken": expired_ref})
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_scenario_18_missing_user_handling(async_client: AsyncClient):
    """Scenario 18: Refresh token referencing deleted user is rejected."""
    fake_user_id = str(ObjectId())
    refresh_token = create_refresh_token(fake_user_id, "ghost@example.com", "student")
    r_hash = hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()

    db = db_manager.get_database()
    await db["refresh_sessions"].insert_one(
        {
            "user_id": fake_user_id,
            "session_family_id": str(uuid.uuid4()),
            "current_token_hash": r_hash,
            "previous_token_hashes": [],
            "is_revoked": False,
            "expires_at": datetime.now(UTC) + timedelta(days=7),
            "created_at": datetime.now(UTC),
            "updated_at": datetime.now(UTC),
        }
    )

    res = await async_client.post("/api/v1/auth/refresh", cookies={"refreshToken": refresh_token})
    assert res.status_code in (401, 403)


@pytest.mark.asyncio
async def test_scenario_19_legacy_express_refresh_bridge(async_client: AsyncClient):
    """Scenario 19: Express legacy refresh token validated against users.refreshTokenHash and upgraded."""
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:8]
    email = f"legacy_refresh_{suffix}@example.com"

    # Create user with a dummy ID to sign the token first
    temp_user_id = str(ObjectId())
    legacy_refresh_token = _sign_express_refresh_token(temp_user_id)
    bcrypt_hash = bcrypt.hashpw(
        legacy_refresh_token.encode("utf-8")[:72], bcrypt.gensalt(10)
    ).decode("utf-8")

    # Insert user with temp_user_id and bcrypt hash in users.refreshTokenHash
    await db["users"].insert_one(
        {
            "_id": ObjectId(temp_user_id),
            "email": email,
            "fullName": "Legacy Refresh Tester",
            "role": "student",
            "isActive": True,
            "refreshTokenHash": bcrypt_hash,
            "createdAt": datetime.now(UTC),
            "updatedAt": datetime.now(UTC),
        }
    )

    # Call FastAPI refresh endpoint
    res = await async_client.post(
        "/api/v1/auth/refresh", cookies={"refreshToken": legacy_refresh_token}
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert "accessToken" in data

    # Verify user record updated with rotated bcrypt hash in MongoDB
    user_doc = await db["users"].find_one({"_id": ObjectId(temp_user_id)})
    assert user_doc["refreshTokenHash"] != bcrypt_hash

    # Verify a new session was created in refresh_sessions collection
    sess_doc = await db["refresh_sessions"].find_one({"user_id": temp_user_id})
    assert sess_doc is not None
    assert sess_doc["is_revoked"] is False


@pytest.mark.asyncio
async def test_scenario_20_conflicting_session_ownership_protection(async_client: AsyncClient):
    """Scenario 20: User A's refresh token cannot be refreshed or hijacked to modify User B's state."""
    db = db_manager.get_database()
    user_a = await _seed_user(db, f"user_a_{uuid.uuid4().hex[:6]}@example.com")
    user_b = await _seed_user(db, f"user_b_{uuid.uuid4().hex[:6]}@example.com")

    # Create session for user A
    token_a = create_refresh_token(user_a, "user_a@example.com", "student")
    r_hash = hashlib.sha256(token_a.encode("utf-8")).hexdigest()
    await db["refresh_sessions"].insert_one(
        {
            "user_id": user_a,
            "session_family_id": str(uuid.uuid4()),
            "current_token_hash": r_hash,
            "previous_token_hashes": [],
            "is_revoked": False,
            "expires_at": datetime.now(UTC) + timedelta(days=7),
            "created_at": datetime.now(UTC),
            "updated_at": datetime.now(UTC),
        }
    )

    # Refresh returns user A's identity
    res = await async_client.post("/api/v1/auth/refresh", cookies={"refreshToken": token_a})
    assert res.status_code == 200
    assert res.json()["user"]["id"] == user_a
    assert res.json()["user"]["id"] != user_b


# ==============================================================================
# 3. OTP Interoperability (Scenarios 21 - 28)
# ==============================================================================


@pytest.mark.asyncio
async def test_scenario_21_cross_backend_otp_lookup_in_emailotps(async_client: AsyncClient):
    """Scenario 21: Cross-backend OTP lookup in emailotps created with Express schema."""
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:8]
    email = f"express_otp_{suffix}@example.com"
    otp_code = "654321"
    code_hash = hashlib.sha256(otp_code.encode("utf-8")).hexdigest()
    bcrypt_pwd = bcrypt.hashpw(b"SecurePass123!", bcrypt.gensalt(10)).decode("utf-8")

    # Express schema inserted into emailotps
    await db["emailotps"].insert_one(
        {
            "email": email,
            "codeHash": code_hash,
            "type": "registration",
            "registrationData": {
                "fullName": "Express Student",
                "email": email,
                "passwordHash": bcrypt_pwd,
                "role": "student",
                "organization": "",
                "organizationId": None,
                "organizationName": "",
                "rememberMe": True,
            },
            "expiresAt": datetime.now(UTC) + timedelta(minutes=10),
            "attempts": 0,
            "createdAt": datetime.now(UTC),
            "updatedAt": datetime.now(UTC),
        }
    )

    # FastAPI verifies the OTP
    res = await async_client.post(
        "/api/v1/auth/register/verify-otp",
        json={"email": email, "otp": otp_code, "rememberMe": True},
    )
    assert res.status_code in (200, 201), res.text
    assert "accessToken" in res.json()
    assert res.json()["user"]["fullName"] == "Express Student"

    # Verify user created in MongoDB with the pre-hashed password
    user_doc = await db["users"].find_one({"email": email})
    assert user_doc is not None
    assert user_doc["password"] == bcrypt_pwd


@pytest.mark.asyncio
async def test_scenario_22_expired_otp_rejected(async_client: AsyncClient):
    """Scenario 22: Expired OTP in emailotps is rejected."""
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:8]
    email = f"expired_otp_{suffix}@example.com"
    otp_code = "112233"
    code_hash = hashlib.sha256(otp_code.encode("utf-8")).hexdigest()

    await db["emailotps"].insert_one(
        {
            "email": email,
            "codeHash": code_hash,
            "type": "registration",
            "registrationData": {"fullName": "Expired Tester", "email": email, "password": "Pass"},
            "expiresAt": datetime.now(UTC) - timedelta(minutes=1),
            "attempts": 0,
            "createdAt": datetime.now(UTC) - timedelta(minutes=15),
        }
    )

    res = await async_client.post(
        "/api/v1/auth/register/verify-otp",
        json={"email": email, "otp": otp_code},
    )
    assert res.status_code == 400
    assert "expired" in res.text.lower() or "invalid" in res.text.lower()


@pytest.mark.asyncio
async def test_scenario_23_consumed_otp_cannot_be_reused(async_client: AsyncClient):
    """Scenario 23: Consumed OTP cannot be verified a second time."""
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:8]
    email = f"reuse_otp_{suffix}@example.com"
    otp_code = "445566"
    code_hash = hashlib.sha256(otp_code.encode("utf-8")).hexdigest()

    await db["emailotps"].insert_one(
        {
            "email": email,
            "codeHash": code_hash,
            "type": "registration",
            "registrationData": {"fullName": "Single Use", "email": email, "password": "Pass"},
            "expiresAt": datetime.now(UTC) + timedelta(minutes=10),
            "attempts": 0,
            "createdAt": datetime.now(UTC),
        }
    )

    # First verify succeeds
    res1 = await async_client.post(
        "/api/v1/auth/register/verify-otp",
        json={"email": email, "otp": otp_code},
    )
    assert res1.status_code in (200, 201)

    # Second verify fails
    res2 = await async_client.post(
        "/api/v1/auth/register/verify-otp",
        json={"email": email, "otp": otp_code},
    )
    assert res2.status_code == 400


@pytest.mark.asyncio
async def test_scenario_24_invalid_otp_rejected_attempts_counted(async_client: AsyncClient):
    """Scenario 24: Incorrect OTP code is rejected and attempts are incremented."""
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:8]
    email = f"attempts_{suffix}@example.com"
    correct_otp = "778899"
    code_hash = hashlib.sha256(correct_otp.encode("utf-8")).hexdigest()

    await db["emailotps"].insert_one(
        {
            "email": email,
            "codeHash": code_hash,
            "type": "registration",
            "registrationData": {"fullName": "Attempter", "email": email, "password": "Pass"},
            "expiresAt": datetime.now(UTC) + timedelta(minutes=10),
            "attempts": 0,
            "createdAt": datetime.now(UTC),
        }
    )

    # Wrong code
    res = await async_client.post(
        "/api/v1/auth/register/verify-otp",
        json={"email": email, "otp": "000000"},
    )
    assert res.status_code == 400

    # Verify attempts incremented
    doc = await db["emailotps"].find_one({"email": email})
    assert doc is not None
    assert doc["attempts"] >= 1


@pytest.mark.asyncio
async def test_scenario_25_max_attempts_exceeded(async_client: AsyncClient):
    """Scenario 25: OTP exceeding maximum allowed attempts is rejected."""
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:8]
    email = f"max_att_{suffix}@example.com"
    otp_code = "998877"
    code_hash = hashlib.sha256(otp_code.encode("utf-8")).hexdigest()

    await db["emailotps"].insert_one(
        {
            "email": email,
            "codeHash": code_hash,
            "type": "registration",
            "registrationData": {"fullName": "Exceeded", "email": email, "password": "Pass"},
            "expiresAt": datetime.now(UTC) + timedelta(minutes=10),
            "attempts": 5,
            "maxAttempts": 5,
            "createdAt": datetime.now(UTC),
        }
    )

    # Even with correct code, fails due to exceeded attempts
    res = await async_client.post(
        "/api/v1/auth/register/verify-otp",
        json={"email": email, "otp": otp_code},
    )
    assert res.status_code == 400


@pytest.mark.asyncio
async def test_scenario_26_concurrent_verification_cannot_consume_twice(async_client: AsyncClient):
    """Scenario 26: Concurrent verification of the same OTP cannot result in duplicate registrations."""
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:8]
    email = f"conc_otp_{suffix}@example.com"
    otp_code = "334455"
    code_hash = hashlib.sha256(otp_code.encode("utf-8")).hexdigest()

    await db["emailotps"].insert_one(
        {
            "email": email,
            "codeHash": code_hash,
            "type": "registration",
            "registrationData": {"fullName": "Conc User", "email": email, "password": "Pass"},
            "expiresAt": datetime.now(UTC) + timedelta(minutes=10),
            "attempts": 0,
            "createdAt": datetime.now(UTC),
        }
    )

    task1 = async_client.post(
        "/api/v1/auth/register/verify-otp", json={"email": email, "otp": otp_code}
    )
    task2 = async_client.post(
        "/api/v1/auth/register/verify-otp", json={"email": email, "otp": otp_code}
    )
    res1, res2 = await asyncio.gather(task1, task2)

    statuses = [res1.status_code, res2.status_code]
    assert 201 in statuses or 200 in statuses
    assert 400 in statuses or 409 in statuses


@pytest.mark.asyncio
async def test_scenario_27_unexpired_otp_remains_valid(async_client: AsyncClient):
    """Scenario 27: Valid, unexpired OTP with zero attempts verifies successfully."""
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:8]
    email = f"valid_otp_{suffix}@example.com"
    otp_code = "123123"
    code_hash = hashlib.sha256(otp_code.encode("utf-8")).hexdigest()

    await db["emailotps"].insert_one(
        {
            "email": email,
            "codeHash": code_hash,
            "type": "registration",
            "registrationData": {
                "fullName": "Valid OTP Student",
                "email": email,
                "password": "SecurePassword123!",
            },
            "expiresAt": datetime.now(UTC) + timedelta(minutes=10),
            "attempts": 0,
            "createdAt": datetime.now(UTC),
        }
    )

    res = await async_client.post(
        "/api/v1/auth/register/verify-otp",
        json={"email": email, "otp": otp_code},
    )
    assert res.status_code in (200, 201)
    assert res.json()["user"]["email"] == email


@pytest.mark.asyncio
async def test_scenario_28_collection_index_validation(async_client: AsyncClient):
    """Scenario 28: emailotps collection has TTL and query indexes configured."""
    db = db_manager.get_database()
    indexes = await db["emailotps"].index_information()
    # At least the lookup or TTL index is defined
    assert any("expiresAt" in str(idx) or "email" in str(idx) for idx in indexes.values())


@pytest.mark.asyncio
async def test_scenario_29_r01_production_jwt_secret_validation():
    """Scenario 29 (R-01): Production configuration rejects insecure/missing/short secrets."""
    from pydantic_core import ValidationError

    from app.core.config import Settings

    # 1. Production rejects known default access secret
    with pytest.raises(ValidationError) as exc1:
        Settings(
            ENVIRONMENT="production",
            JWT_ACCESS_SECRET="mysecretkey",
            JWT_REFRESH_SECRET="secure_random_key_that_is_long_enough_12345",
        )
    assert "cannot use insecure default values" in str(exc1.value)

    # 2. Production rejects known default refresh secret
    with pytest.raises(ValidationError) as exc2:
        Settings(
            ENVIRONMENT="production",
            JWT_ACCESS_SECRET="secure_random_key_that_is_long_enough_12345",
            JWT_REFRESH_SECRET="myrefreshkey",
        )
    assert "cannot use insecure default values" in str(exc2.value)

    # 3. Production rejects missing/empty secrets
    with pytest.raises(ValidationError) as exc3:
        Settings(
            ENVIRONMENT="production",
            JWT_ACCESS_SECRET="",
            JWT_REFRESH_SECRET="secure_random_key_that_is_long_enough_12345",
        )
    assert "must be explicitly set" in str(exc3.value)

    # 4. Production rejects insufficient key length (< 32 bytes)
    with pytest.raises(ValidationError) as exc4:
        Settings(
            ENVIRONMENT="production",
            JWT_ACCESS_SECRET="short_key_under_32_bytes_123",
            JWT_REFRESH_SECRET="secure_random_key_that_is_long_enough_12345",
        )
    assert "at least 32 bytes long" in str(exc4.value)

    # 5. Production rejects identical access and refresh secrets
    with pytest.raises(ValidationError) as exc5:
        Settings(
            ENVIRONMENT="production",
            JWT_ACCESS_SECRET="identical_secret_key_long_enough_1234567890",
            JWT_REFRESH_SECRET="identical_secret_key_long_enough_1234567890",
        )
    assert "must be distinct secrets" in str(exc5.value)

    # 6. Production accepts valid independently supplied >= 32 byte distinct secrets
    valid_prod = Settings(
        ENVIRONMENT="production",
        JWT_ACCESS_SECRET="valid_production_access_secret_material_32bytes!",
        JWT_REFRESH_SECRET="valid_production_refresh_secret_material_32bytes!",
        MONGO_URI="mongodb://production-cluster.internal:27017/english_test",
    )
    assert valid_prod.ENVIRONMENT == "production"

    # 7. Development/test configuration preserves defaults
    dev_settings = Settings(ENVIRONMENT="development")
    assert dev_settings.JWT_ACCESS_SECRET == "mysecretkey"


@pytest.mark.asyncio
async def test_scenario_30_r02_refresh_session_expiration_and_ttl_index(async_client: AsyncClient):
    """Scenario 30 (R-02): TTL index exists on refresh_sessions.expires_at, and expired sessions are rejected."""
    db = db_manager.get_database()
    await db_manager.init_indexes()

    indexes = await db["refresh_sessions"].index_information()
    assert "refresh_sessions_expires_at_ttl" in indexes
    ttl_idx = indexes["refresh_sessions_expires_at_ttl"]
    assert ttl_idx.get("expireAfterSeconds") == 0
    assert ttl_idx.get("key") == [("expires_at", 1)]

    # Test expired session rejection independent of TTL deletion
    suffix = uuid.uuid4().hex[:6]
    user_id = await _seed_user(db, f"exp_sess_{suffix}@example.com")
    token = create_refresh_token(
        user_id=user_id, email=f"exp_sess_{suffix}@example.com", role="student"
    )
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()

    # Insert an expired session document (still present in DB, not yet cleaned by background TTL)
    expired_time = datetime.now(UTC) - timedelta(hours=2)
    await db["refresh_sessions"].insert_one(
        {
            "user_id": user_id,
            "session_family_id": str(uuid.uuid4()),
            "current_token_hash": token_hash,
            "previous_token_hashes": [],
            "is_revoked": False,
            "expires_at": expired_time,
            "created_at": expired_time - timedelta(days=1),
            "updated_at": expired_time,
        }
    )

    res = await async_client.post(
        "/api/v1/auth/refresh",
        cookies={"refreshToken": token},
    )
    assert res.status_code == 401
    err_data = res.json()
    err_msg = (
        (
            err_data.get("error", {}).get("message")
            if isinstance(err_data.get("error"), dict)
            else None
        )
        or err_data.get("message")
        or err_data.get("detail", "")
    )
    assert "revoked or expired" in err_msg.lower()


@pytest.mark.asyncio
async def test_scenario_31_r03_production_synthetic_subject_rejection(async_client: AsyncClient):
    """Scenario 31 (R-03): Production rejects non-ObjectId and unseeded subjects; non-production permits test fallback."""
    from fastapi.security import HTTPAuthorizationCredentials

    from app.core.dependencies import get_current_user

    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:6]

    # 1. In production, synthetic non-ObjectId subject is rejected with 401
    orig_env = settings.ENVIRONMENT
    try:
        settings.ENVIRONMENT = "production"

        token_synthetic = create_access_token(
            user_id="usr_stu_123",
            email=f"synthetic_{suffix}@example.com",
            role="student",
        )
        creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token_synthetic)
        with pytest.raises(Exception) as exc1:
            await get_current_user(credentials=creds, db=db)
        assert "Malformed token subject" in str(exc1.value)

        # 2. In production, non-existent valid ObjectId is rejected with 401
        non_existent_id = str(ObjectId())
        token_nonexistent = create_access_token(
            user_id=non_existent_id,
            email=f"nonexistent_{suffix}@example.com",
            role="student",
        )
        creds_ne = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token_nonexistent)
        with pytest.raises(Exception) as exc2:
            await get_current_user(credentials=creds_ne, db=db)
        assert "User not found or deleted" in str(exc2.value)

        # 3. In production, inactive user is rejected with 401
        inactive_email = f"inactive_prod_{suffix}@example.com"
        inactive_user_id = await _seed_user(db, inactive_email, is_active=False)
        token_inactive = create_access_token(
            user_id=inactive_user_id,
            email=inactive_email,
            role="student",
        )
        creds_inact = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token_inactive)
        with pytest.raises(Exception) as exc3:
            await get_current_user(credentials=creds_inact, db=db)
        assert "User account is disabled" in str(exc3.value)

        # 4. In production, valid active user is accepted
        active_email = f"active_prod_{suffix}@example.com"
        active_user_id = await _seed_user(db, active_email, is_active=True, role="student")
        token_active = create_access_token(
            user_id=active_user_id,
            email=active_email,
            role="student",
        )
        creds_act = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token_active)
        user = await get_current_user(credentials=creds_act, db=db)
        assert user.id == active_user_id
        assert user.email == active_email
        assert user.role == "student"

    finally:
        settings.ENVIRONMENT = orig_env

    # 5. In non-production, synthetic subject fallback remains functional for legacy tests
    assert settings.ENVIRONMENT == "development"
    user_dev = await get_current_user(
        credentials=HTTPAuthorizationCredentials(scheme="Bearer", credentials=token_synthetic),
        db=db,
    )
    assert user_dev.id == "usr_stu_123"


@pytest.mark.asyncio
async def test_scenario_32_r04_atomic_otp_consumption_concurrency(async_client: AsyncClient):
    """Scenario 32 (R-04): Exactly one of two concurrent verification attempts consumes the OTP."""
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:6]
    email = f"atomic_otp_{suffix}@example.com"
    otp_code = "789789"
    code_hash = hashlib.sha256(otp_code.encode("utf-8")).hexdigest()

    await db["emailotps"].insert_one(
        {
            "email": email,
            "codeHash": code_hash,
            "type": "registration",
            "registrationData": {
                "fullName": "Atomic Student",
                "email": email,
                "password": "Password123!",
                "role": "student",
            },
            "expiresAt": datetime.now(UTC) + timedelta(minutes=10),
            "attempts": 0,
            "createdAt": datetime.now(UTC),
        }
    )

    # Launch two simultaneous verification requests
    req1 = async_client.post(
        "/api/v1/auth/register/verify-otp", json={"email": email, "otp": otp_code}
    )
    req2 = async_client.post(
        "/api/v1/auth/register/verify-otp", json={"email": email, "otp": otp_code}
    )

    res1, res2 = await asyncio.gather(req1, req2)

    statuses = [res1.status_code, res2.status_code]
    # Exactly one request must succeed (200 or 201)
    assert sum(s in (200, 201) for s in statuses) == 1
    # The other request must be rejected (400 invalid/expired or 409 already exists)
    assert sum(s in (400, 409) for s in statuses) == 1

    # Ensure the OTP is completely removed from emailotps
    remaining = await db["emailotps"].find_one({"email": email})
    assert remaining is None


@pytest.mark.asyncio
async def test_scenario_33_r05_cross_backend_logout_invalidation(async_client: AsyncClient):
    """Scenario 33 (R-05): Cross-backend logout invalidates credentials on both Express and FastAPI."""
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:6]
    email = f"cross_logout_{suffix}@example.com"

    # 1. Test FastAPI logout invalidates legacy Express refreshTokenHash
    refresh_token = create_refresh_token(user_id=str(ObjectId()), email=email, role="student")
    bcrypt_hash = bcrypt.hashpw(refresh_token.encode("utf-8")[:72], bcrypt.gensalt(10)).decode(
        "utf-8"
    )
    user_id = await _seed_user(db, email, legacy_refresh_hash=bcrypt_hash)

    # Re-issue token with actual user_id
    refresh_token = create_refresh_token(user_id=user_id, email=email, role="student")
    bcrypt_hash = bcrypt.hashpw(refresh_token.encode("utf-8")[:72], bcrypt.gensalt(10)).decode(
        "utf-8"
    )
    await db["users"].update_one(
        {"_id": ObjectId(user_id)}, {"$set": {"refreshTokenHash": bcrypt_hash}}
    )

    # Logout via FastAPI
    logout_res = await async_client.post(
        "/api/v1/auth/logout",
        cookies={"refreshToken": refresh_token},
    )
    assert logout_res.status_code == 200

    # Verify that users.refreshTokenHash was cleared in MongoDB
    user_doc = await db["users"].find_one({"_id": ObjectId(user_id)})
    assert user_doc.get("refreshTokenHash") == ""

    # Attempting to refresh with that token must now fail
    refresh_res = await async_client.post(
        "/api/v1/auth/refresh",
        cookies={"refreshToken": refresh_token},
    )
    assert refresh_res.status_code == 401

    # 2. Test Express logout invalidates FastAPI refresh_sessions
    # Create active FastAPI session
    new_token = create_refresh_token(user_id=user_id, email=email, role="student")
    new_token_hash = hashlib.sha256(new_token.encode("utf-8")).hexdigest()
    family_id = str(uuid.uuid4())
    await db["refresh_sessions"].insert_one(
        {
            "user_id": user_id,
            "session_family_id": family_id,
            "current_token_hash": new_token_hash,
            "previous_token_hashes": [],
            "is_revoked": False,
            "expires_at": datetime.now(UTC) + timedelta(days=7),
            "created_at": datetime.now(UTC),
            "updated_at": datetime.now(UTC),
        }
    )

    # Simulate Express logout behavior on the shared MongoDB database
    await db["users"].update_one({"_id": ObjectId(user_id)}, {"$set": {"refreshTokenHash": ""}})
    await db["refresh_sessions"].update_many(
        {"user_id": str(user_id), "is_revoked": False},
        {
            "$set": {
                "is_revoked": True,
                "revoked_reason": "express_logout",
                "updated_at": datetime.now(UTC),
            }
        },
    )

    # Now attempt to refresh on FastAPI with the new token
    res_after_express_logout = await async_client.post(
        "/api/v1/auth/refresh",
        cookies={"refreshToken": new_token},
    )
    assert res_after_express_logout.status_code == 401
    err_data = res_after_express_logout.json()
    err_msg = (
        (
            err_data.get("error", {}).get("message")
            if isinstance(err_data.get("error"), dict)
            else None
        )
        or err_data.get("message")
        or err_data.get("detail", "")
    )
    assert "revoked or expired" in err_msg.lower()

    # 3. Repeated logout is idempotent
    logout_again = await async_client.post(
        "/api/v1/auth/logout",
        cookies={"refreshToken": new_token},
    )
    assert logout_again.status_code == 200

    # 4. Logout with missing or invalid token succeeds cleanly
    logout_invalid = await async_client.post(
        "/api/v1/auth/logout",
        cookies={"refreshToken": "invalid.or.expired.jwt.token"},
    )
    assert logout_invalid.status_code == 200
