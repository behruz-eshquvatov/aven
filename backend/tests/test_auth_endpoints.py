import hashlib
import uuid
from datetime import UTC

import bcrypt
import pytest
from httpx import AsyncClient

from app.infrastructure.database import db_manager


@pytest.mark.asyncio
async def test_check_email_availability(async_client: AsyncClient):
    unique_email = f"test_{uuid.uuid4().hex[:8]}@example.com"

    # Initially available
    res = await async_client.post("/api/v1/auth/check-email", json={"email": unique_email})
    assert res.status_code == 200
    data = res.json()
    assert data["available"] is True

    # Register this user directly
    reg_payload = {
        "fullName": "Test Availability",
        "email": unique_email,
        "password": "StrongPassword123!",
        "confirmPassword": "StrongPassword123!",
        "role": "student",
    }
    reg_res = await async_client.post("/api/v1/auth/register", json=reg_payload)
    assert reg_res.status_code in (200, 201)

    # Now email is unavailable
    res2 = await async_client.post("/api/v1/auth/check-email", json={"email": unique_email})
    assert res2.status_code == 200
    data2 = res2.json()
    assert data2["available"] is False


@pytest.mark.asyncio
async def test_direct_registration_and_login(async_client: AsyncClient):
    unique_email = f"student_{uuid.uuid4().hex[:8]}@example.com"
    password = "MySecurePassword123!"

    reg_payload = {
        "fullName": "Student Jane",
        "email": unique_email,
        "password": password,
        "confirmPassword": password,
        "role": "student",
    }
    res = await async_client.post("/api/v1/auth/register", json=reg_payload)
    assert res.status_code in (200, 201)
    body = res.json()
    assert "accessToken" in body
    assert body["user"]["email"] == unique_email
    assert body["user"]["fullName"] == "Student Jane"
    assert body["user"]["role"] == "student"

    # Check cookies
    cookies = res.cookies
    assert "refreshToken" in cookies
    assert len(cookies["refreshToken"]) > 20

    # Check database: user has Argon2id hash and studentprofiles document was created
    db = db_manager.get_database()
    user_doc = await db["users"].find_one({"email": unique_email})
    assert user_doc is not None
    assert user_doc["password"].startswith("$argon2id$")

    profile_doc = await db["studentprofiles"].find_one({"studentId": unique_email})
    assert profile_doc is not None
    assert profile_doc["fullName"] == "Student Jane"

    # Duplicate registration should be rejected
    dup_res = await async_client.post("/api/v1/auth/register", json=reg_payload)
    assert dup_res.status_code == 409

    # Login with valid credentials
    login_res = await async_client.post(
        "/api/v1/auth/login",
        json={"email": unique_email, "password": password},
    )
    assert login_res.status_code == 200
    login_body = login_res.json()
    assert "accessToken" in login_body
    assert login_body["user"]["email"] == unique_email


@pytest.mark.asyncio
async def test_login_invalid_credentials_and_suspended(async_client: AsyncClient):
    unique_email = f"user_{uuid.uuid4().hex[:8]}@example.com"
    password = "CorrectPassword123!"

    # Register user
    await async_client.post(
        "/api/v1/auth/register",
        json={
            "fullName": "Suspended Test",
            "email": unique_email,
            "password": password,
            "confirmPassword": password,
            "role": "student",
        },
    )

    # Wrong password
    res_wrong = await async_client.post(
        "/api/v1/auth/login",
        json={"email": unique_email, "password": "WrongPassword123!"},
    )
    assert res_wrong.status_code == 401
    assert "INVALID_CREDENTIALS" in res_wrong.text

    # Suspended account
    db = db_manager.get_database()
    await db["users"].update_one({"email": unique_email}, {"$set": {"isActive": False}})

    res_suspended = await async_client.post(
        "/api/v1/auth/login",
        json={"email": unique_email, "password": password},
    )
    assert res_suspended.status_code == 403
    assert "ACCOUNT_SUSPENDED" in res_suspended.text


@pytest.mark.asyncio
async def test_legacy_bcrypt_verification_and_auto_upgrade(async_client: AsyncClient):
    """
    Verifies that legacy accounts hashed with bcrypt can log in seamlessly
    and their stored hash is transparently upgraded to modern Argon2id.
    """
    unique_email = f"legacy_{uuid.uuid4().hex[:8]}@example.com"
    plain_password = "LegacyBcryptPassword123!"

    # Create real bcrypt hash
    salt = bcrypt.gensalt(10)
    bcrypt_hash = bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")
    assert bcrypt_hash.startswith("$2b$")

    db = db_manager.get_database()
    await db["users"].insert_one(
        {
            "fullName": "Legacy User",
            "email": unique_email,
            "password": bcrypt_hash,
            "role": "student",
            "organization": "",
            "organizationId": None,
            "organizationName": "",
            "isActive": True,
        }
    )

    # Login with plain password
    login_res = await async_client.post(
        "/api/v1/auth/login",
        json={"email": unique_email, "password": plain_password},
    )
    assert login_res.status_code == 200
    assert "accessToken" in login_res.json()

    # Verify transparent hash upgrade to Argon2id in MongoDB
    updated_user = await db["users"].find_one({"email": unique_email})
    assert updated_user is not None
    assert updated_user["password"].startswith("$argon2id$")


@pytest.mark.asyncio
async def test_refresh_token_rotation_and_reuse_detection(async_client: AsyncClient):
    unique_email = f"rotation_{uuid.uuid4().hex[:8]}@example.com"
    password = "RotatePassword123!"

    # Register
    reg_res = await async_client.post(
        "/api/v1/auth/register",
        json={
            "fullName": "Rotation Test",
            "email": unique_email,
            "password": password,
            "confirmPassword": password,
            "role": "student",
        },
    )
    assert reg_res.status_code in (200, 201)
    refresh_token_1 = reg_res.cookies.get("refreshToken")
    assert refresh_token_1 is not None

    # Step 1: Use refresh_token_1 to rotate
    rotate_res = await async_client.post(
        "/api/v1/auth/refresh",
        cookies={"refreshToken": refresh_token_1},
    )
    assert rotate_res.status_code == 200
    rotate_body = rotate_res.json()
    assert "accessToken" in rotate_body
    refresh_token_2 = rotate_res.cookies.get("refreshToken")
    assert refresh_token_2 is not None
    assert refresh_token_2 != refresh_token_1

    # Step 2: Replay Attack Simulation!
    # Malicious actor or network replay sends the already rotated refresh_token_1 again!
    replay_res = await async_client.post(
        "/api/v1/auth/refresh",
        cookies={"refreshToken": refresh_token_1},
    )
    assert replay_res.status_code == 401
    assert "TOKEN_REUSE_DETECTED" in replay_res.text

    # Step 3: Verify the entire token family was revoked!
    # Even the latest refresh_token_2 should now be rejected because the session was revoked
    subsequent_res = await async_client.post(
        "/api/v1/auth/refresh",
        cookies={"refreshToken": refresh_token_2},
    )
    assert subsequent_res.status_code == 401


@pytest.mark.asyncio
async def test_logout_clears_cookie_and_allows_login_again(async_client: AsyncClient):
    unique_email = f"logout_{uuid.uuid4().hex[:8]}@example.com"
    password = "LogoutPassword123!"

    reg_res = await async_client.post(
        "/api/v1/auth/register",
        json={
            "fullName": "Logout User",
            "email": unique_email,
            "password": password,
            "confirmPassword": password,
            "role": "student",
        },
    )
    refresh_token = reg_res.cookies.get("refreshToken")

    # Logout
    logout_res = await async_client.post(
        "/api/v1/auth/logout",
        cookies={"refreshToken": refresh_token},
    )
    assert logout_res.status_code == 200

    # Refresh should now fail
    refresh_res = await async_client.post(
        "/api/v1/auth/refresh",
        cookies={"refreshToken": refresh_token},
    )
    assert refresh_res.status_code == 401

    login_res = await async_client.post(
        "/api/v1/auth/login",
        json={"email": unique_email, "password": password, "rememberMe": True},
    )
    assert login_res.status_code == 200
    assert login_res.json()["user"]["email"] == unique_email
    assert login_res.cookies.get("refreshToken") != refresh_token
    assert login_res.cookies.get("refreshToken")


@pytest.mark.asyncio
async def test_password_reset_and_change_workflows(async_client: AsyncClient):
    unique_email = f"reset_{uuid.uuid4().hex[:8]}@example.com"
    initial_password = "InitialPassword123!"
    new_password = "NewResetPassword456!"

    # Register user
    reg_res = await async_client.post(
        "/api/v1/auth/register",
        json={
            "fullName": "Reset User",
            "email": unique_email,
            "password": initial_password,
            "confirmPassword": initial_password,
            "role": "student",
        },
    )
    access_token = reg_res.json()["accessToken"]

    # 1. Test authenticated Change Password
    change_res = await async_client.post(
        "/api/v1/auth/change-password",
        headers={"Authorization": f"Bearer {access_token}"},
        json={
            "currentPassword": initial_password,
            "newPassword": "ChangedPassword789!",
            "confirmPassword": "ChangedPassword789!",
        },
    )
    assert change_res.status_code == 200

    # Old password no longer works
    fail_login = await async_client.post(
        "/api/v1/auth/login",
        json={"email": unique_email, "password": initial_password},
    )
    assert fail_login.status_code == 401

    # New changed password works
    success_login = await async_client.post(
        "/api/v1/auth/login",
        json={"email": unique_email, "password": "ChangedPassword789!"},
    )
    assert success_login.status_code == 200

    # 2. Test Forgot Password & Reset Token flow
    raw_token = "secure_reset_token_test_12345"
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    from datetime import datetime, timedelta

    db = db_manager.get_database()
    await db["users"].update_one(
        {"email": unique_email},
        {
            "$set": {
                "resetPasswordTokenHash": token_hash,
                "resetPasswordExpiresAt": datetime.now(UTC) + timedelta(hours=1),
            }
        },
    )

    # Verify reset token
    verify_res = await async_client.post(
        "/api/v1/auth/reset-password/verify",
        json={"token": raw_token},
    )
    assert verify_res.status_code == 200

    # Reset password
    reset_res = await async_client.post(
        "/api/v1/auth/reset-password",
        json={
            "token": raw_token,
            "password": new_password,
            "confirmPassword": new_password,
        },
    )
    assert reset_res.status_code == 200

    # Verify login with new reset password
    final_login = await async_client.post(
        "/api/v1/auth/login",
        json={"email": unique_email, "password": new_password},
    )
    assert final_login.status_code == 200


@pytest.mark.asyncio
async def test_get_current_user_profile(async_client: AsyncClient):
    unique_email = f"profile_{uuid.uuid4().hex[:8]}@example.com"
    password = "ProfilePassword123!"

    # Unauthenticated request fails
    unauth_res = await async_client.get("/api/v1/auth/me")
    assert unauth_res.status_code == 401

    # Register and get access token
    reg_res = await async_client.post(
        "/api/v1/auth/register",
        json={
            "fullName": "Profile User",
            "email": unique_email,
            "password": password,
            "confirmPassword": password,
            "role": "teacher",
        },
    )
    token = reg_res.json()["accessToken"]

    # Authenticated profile request succeeds
    auth_res = await async_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert auth_res.status_code == 200
    user_data = auth_res.json()["user"]
    assert user_data["email"] == unique_email
    assert user_data["fullName"] == "Profile User"
    assert user_data["role"] == "teacher"
