import uuid

import pytest
from httpx import AsyncClient

from app.core.security import create_access_token, hash_password
from app.infrastructure.database import db_manager


@pytest.mark.asyncio
async def test_api_v1_discovery_index(async_client: AsyncClient):
    res = await async_client.get("/api/v1/")
    assert res.status_code == 200
    body = res.json()
    assert body["version"] == "v1"
    assert body["service"] == "IELTS Platform API"
    assert "authRoutes" in body


@pytest.mark.asyncio
async def test_legacy_student_and_teacher_password_update(async_client: AsyncClient):
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:6]
    stu_id = f"usr_stu_{suffix}"
    tch_id = f"usr_tch_{suffix}"
    old_pw = "Pass1234!"
    new_pw = "NewPass1234!"

    await db["users"].insert_many(
        [
            {
                "_id": stu_id,
                "email": f"stu_{suffix}@test.com",
                "fullName": "Student One",
                "role": "student",
                "password": hash_password(old_pw),
                "isActive": True,
            },
            {
                "_id": tch_id,
                "email": f"tch_{suffix}@test.com",
                "fullName": "Teacher One",
                "role": "teacher",
                "password": hash_password(old_pw),
                "isActive": True,
            },
        ]
    )

    try:
        stu_token = create_access_token(stu_id, f"stu_{suffix}@test.com", "student")
        res_stu = await async_client.patch(
            "/api/v1/students/me/profile/password",
            json={
                "currentPassword": old_pw,
                "newPassword": new_pw,
                "confirmNewPassword": new_pw,
            },
            headers={"Authorization": f"Bearer {stu_token}"},
        )
        assert res_stu.status_code == 200

        tch_token = create_access_token(tch_id, f"tch_{suffix}@test.com", "teacher")
        res_tch = await async_client.patch(
            "/api/v1/teacher/me/profile/password",
            json={
                "currentPassword": old_pw,
                "newPassword": new_pw,
                "confirmNewPassword": new_pw,
            },
            headers={"Authorization": f"Bearer {tch_token}"},
        )
        assert res_tch.status_code == 200
    finally:
        await db["users"].delete_many({"_id": {"$in": [stu_id, tch_id]}})
        await db["refresh_sessions"].delete_many({"userId": {"$in": [stu_id, tch_id]}})


@pytest.mark.asyncio
async def test_student_email_change_otp_request_and_verify(
    async_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:6]
    stu_id = f"usr_stu_email_{suffix}"
    old_email = f"old_{suffix}@test.com"
    new_email = f"new_{suffix}@test.com"
    pw = "Pass1234!"
    captured_codes: list[str] = []

    async def fake_send_otp(self, to_email: str, code: str, full_name: str = "") -> bool:
        captured_codes.append(code)
        return True

    from app.modules.identity.infrastructure.email_service import EmailService

    monkeypatch.setattr(EmailService, "send_otp", fake_send_otp)

    await db["users"].insert_one(
        {
            "_id": stu_id,
            "email": old_email,
            "fullName": "Email Student",
            "role": "student",
            "password": hash_password(pw),
            "isActive": True,
        }
    )

    try:
        token = create_access_token(stu_id, old_email, "student")
        headers = {"Authorization": f"Bearer {token}"}

        req_res = await async_client.post(
            "/api/v1/students/me/profile/email/request-otp",
            json={"currentPassword": pw, "nextEmail": new_email},
            headers=headers,
        )
        assert req_res.status_code == 200
        assert req_res.json()["nextEmail"] == new_email
        assert len(captured_codes) == 1

        verify_res = await async_client.post(
            "/api/v1/students/me/profile/email/verify-otp",
            json={"nextEmail": new_email, "code": captured_codes[0]},
            headers=headers,
        )
        assert verify_res.status_code == 200
        assert verify_res.json()["email"] == new_email
    finally:
        await db["users"].delete_one({"_id": stu_id})
        await db["email_otps"].delete_many({"email": new_email})


@pytest.mark.asyncio
async def test_listening_block_latest_attempt(async_client: AsyncClient):
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:6]
    stu_id = f"usr_stu_blk_{suffix}"
    block_id = f"blk_{suffix}"
    attempt_id = f"att_{suffix}"

    await db["listening_attempts"].insert_one(
        {
            "_id": attempt_id,
            "studentId": stu_id,
            "blockId": block_id,
            "testId": block_id,
            "totalQuestions": 10,
            "correctCount": 8,
            "bandScore": 7.0,
        }
    )

    try:
        token = create_access_token(stu_id, f"blk_{suffix}@test.com", "student")
        res = await async_client.get(
            f"/api/v1/listening-blocks/{block_id}/attempts/latest",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 200
        assert res.json()["attempt"]["id"] == attempt_id
        assert res.json()["attempt"]["correctCount"] == 8
    finally:
        await db["listening_attempts"].delete_one({"_id": attempt_id})
