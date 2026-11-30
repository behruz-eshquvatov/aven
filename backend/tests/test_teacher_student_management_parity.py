import uuid

import pytest
from httpx import AsyncClient

from app.core.security import create_access_token
from app.infrastructure.database import db_manager


@pytest.mark.asyncio
async def test_teacher_student_management_parity(async_client: AsyncClient):
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:6]
    org_id = f"org_{suffix}"
    tch_id = f"usr_tch_{suffix}"
    stu_id = f"usr_stu_{suffix}"
    stu_email = f"stu_{suffix}@test.com"
    cls_id = f"cls_{suffix}"
    mem_id = f"mem_{suffix}"

    await db["users"].insert_many(
        [
            {
                "_id": tch_id,
                "email": f"tch_{suffix}@test.com",
                "fullName": "Teacher One",
                "role": "teacher",
                "organizationId": org_id,
                "isActive": True,
            },
            {
                "_id": stu_id,
                "email": stu_email,
                "fullName": "Student One",
                "role": "student",
                "organizationId": org_id,
                "isActive": True,
            },
        ]
    )
    await db["classes"].insert_one(
        {
            "_id": cls_id,
            "teacherId": tch_id,
            "organizationId": org_id,
            "name": "IELTS Cohort",
            "status": "active",
        }
    )
    await db["class_memberships"].insert_one(
        {
            "_id": mem_id,
            "classId": cls_id,
            "teacherId": tch_id,
            "studentId": stu_id,
            "status": "active",
        }
    )
    await db["studentprofiles"].insert_one(
        {
            "_id": f"prof_{suffix}",
            "studentId": stu_id,
            "email": stu_email,
            "fullName": "Student One",
            "targetBand": 7.0,
        }
    )
    await db["studentdailytasks"].insert_one(
        {
            "_id": f"dt_{suffix}",
            "studentId": stu_email,
            "units": [
                {
                    "unitId": "u1",
                    "tasks": [{"taskId": "t1", "status": "pending"}],
                }
            ],
        }
    )
    await db["studentanalytics"].insert_one(
        {
            "_id": f"ana_{suffix}",
            "studentId": stu_email,
            "ranges": {"week": {"overview": {"averageBand": 6.5}}},
            "heatmap": {"months": []},
        }
    )

    try:
        tch_token = create_access_token(tch_id, f"tch_{suffix}@test.com", "teacher", org_id)
        headers = {"Authorization": f"Bearer {tch_token}"}

        # 1. GET /api/v1/students/
        res_list = await async_client.get("/api/v1/students/", headers=headers)
        assert res_list.status_code == 200
        assert any(s["email"] == stu_email for s in res_list.json()["students"])

        # 2. GET /api/v1/students/{student_id}/profile
        res_prof = await async_client.get(f"/api/v1/students/{stu_email}/profile", headers=headers)
        assert res_prof.status_code == 200
        assert res_prof.json()["profile"]["fullName"] == "Student One"

        # 3. PUT /api/v1/students/{student_id}/profile
        res_put_prof = await async_client.put(
            f"/api/v1/students/{stu_email}/profile",
            json={"targetBand": 8.0},
            headers=headers,
        )
        assert res_put_prof.status_code == 200
        assert res_put_prof.json()["profile"]["targetBand"] == 8.0

        # 4. PUT /api/v1/students/{student_id}/daily-tasks
        res_put_dt = await async_client.put(
            f"/api/v1/students/{stu_email}/daily-tasks",
            json={"units": [{"unitId": "u1", "tasks": [{"taskId": "t1", "status": "in_progress"}]}]},
            headers=headers,
        )
        assert res_put_dt.status_code == 200
        assert res_put_dt.json()["units"][0]["tasks"][0]["status"] == "in_progress"

        # 5. PATCH /api/v1/students/{student_id}/daily-tasks/units/{unit_id}/tasks/{task_id}/status
        res_patch_task = await async_client.patch(
            f"/api/v1/students/{stu_email}/daily-tasks/units/u1/tasks/t1/status",
            json={"status": "completed"},
            headers=headers,
        )
        assert res_patch_task.status_code == 200
        assert res_patch_task.json()["task"]["status"] == "completed"

        # 6. GET /api/v1/students/{student_id}/analytics
        res_ana = await async_client.get(f"/api/v1/students/{stu_email}/analytics", headers=headers)
        assert res_ana.status_code == 200
        assert res_ana.json()["studentId"] == stu_email

        # 7. PUT /api/v1/students/{student_id}/analytics
        res_put_ana = await async_client.put(
            f"/api/v1/students/{stu_email}/analytics",
            json={"ranges": {"week": {"overview": {"averageBand": 7.5}}}},
            headers=headers,
        )
        assert res_put_ana.status_code == 200
        assert (
            res_put_ana.json()["analytics"]["ranges"]["week"]["overview"]["averageBand"] == 7.5
        )
    finally:
        await db["users"].delete_many({"_id": {"$in": [tch_id, stu_id]}})
        await db["classes"].delete_one({"_id": cls_id})
        await db["class_memberships"].delete_one({"_id": mem_id})
        await db["studentprofiles"].delete_one({"studentId": stu_id})
        await db["studentdailytasks"].delete_one({"studentId": stu_email})
        await db["studentanalytics"].delete_one({"studentId": stu_email})
