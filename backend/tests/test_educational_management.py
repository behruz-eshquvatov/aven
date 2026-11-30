import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient

from app.core.security import create_access_token
from app.infrastructure.database import db_manager


@pytest.mark.asyncio
async def test_student_profile_lifecycle(async_client: AsyncClient):
    """Verify student profile fetching, default auto-provisioning, and patching."""
    suffix = uuid.uuid4().hex[:6]
    student_id = f"usr_stu_{suffix}"
    student_email = f"student_{suffix}@test.com"
    token = create_access_token(student_id, student_email, "student")
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Fetch current profile (should auto-provision defaults)
    res = await async_client.get("/api/v1/students/me/profile", headers=headers)
    assert res.status_code == 200
    data = res.json()["profile"]
    assert data["studentId"] == student_email
    assert data["email"] == student_email
    assert "subscription" in data
    assert data["subscription"]["planName"] == "Student subscription"

    # 2. Patch student profile
    patch_payload = {
        "fullName": f"Alice Student {suffix}",
        "bio": "Targeting IELTS Academic Band 8.0 for university admission.",
        "targetBand": 8.0,
    }
    res_patch = await async_client.patch(
        "/api/v1/students/me/profile",
        json=patch_payload,
        headers=headers,
    )
    assert res_patch.status_code == 200
    updated_data = res_patch.json()["profile"]
    assert updated_data["fullName"] == patch_payload["fullName"]
    assert updated_data["bio"] == patch_payload["bio"]
    assert updated_data["targetBand"] == 8.0

    # 3. Verify changes persist via fresh GET
    res_verify = await async_client.get("/api/v1/students/me/profile", headers=headers)
    assert res_verify.status_code == 200
    verified = res_verify.json()["profile"]
    assert verified["fullName"] == patch_payload["fullName"]
    assert verified["targetBand"] == 8.0


@pytest.mark.asyncio
async def test_teacher_profile_and_phone_exemption(async_client: AsyncClient):
    """Verify teacher profile updates and setting student phone lock exemptions."""
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:6]
    teacher_id = f"usr_tea_{suffix}"
    teacher_email = f"teacher_{suffix}@test.com"
    student_id = f"usr_stu_exempt_{suffix}"
    student_email = f"student_exempt_{suffix}@test.com"

    now = datetime.now(UTC)
    # Seed teacher user in users collection
    await db["users"].insert_one(
        {
            "_id": teacher_id,
            "email": teacher_email,
            "fullName": f"Dr. Teacher {suffix}",
            "role": "teacher",
            "createdAt": now,
        }
    )

    teacher_token = create_access_token(teacher_id, teacher_email, "teacher")
    headers = {"Authorization": f"Bearer {teacher_token}"}

    # 1. Fetch teacher profile
    res_get = await async_client.get("/api/v1/teacher/me/profile", headers=headers)
    assert res_get.status_code == 200
    assert res_get.json()["profile"]["email"] == teacher_email

    # 2. Update teacher profile
    patch_payload = {
        "fullName": f"Dr. Teacher Advanced {suffix}",
        "bio": "Senior IELTS Examiner and Academic Writing Tutor.",
        "specialization": "IELTS Academic Writing & Speaking",
    }
    res_patch = await async_client.patch(
        "/api/v1/teacher/me/profile",
        json=patch_payload,
        headers=headers,
    )
    assert res_patch.status_code == 200
    t_prof = res_patch.json()["profile"]
    assert t_prof["fullName"] == patch_payload["fullName"]
    assert t_prof["specialization"] == patch_payload["specialization"]

    # 3. Seed student profile to test phone lock exemption
    student_token = create_access_token(student_id, student_email, "student")
    await async_client.get(
        "/api/v1/students/me/profile", headers={"Authorization": f"Bearer {student_token}"}
    )

    # Teacher sets 4-hour temporary phone lock exemption
    res_exempt = await async_client.patch(
        f"/api/v1/teacher/students/{student_email}/phone-exemption",
        json={"mode": "temporary_4h"},
        headers=headers,
    )
    assert res_exempt.status_code == 200
    pe = res_exempt.json()["phoneExemption"]
    assert pe["isExempt"] is True
    assert pe["exemptionType"] == "temporary"
    assert pe["exemptUntil"] is not None

    # Teacher revokes phone exemption
    res_revoke = await async_client.patch(
        f"/api/v1/teacher/students/{student_email}/phone-exemption",
        json={"mode": "default"},
        headers=headers,
    )
    assert res_revoke.status_code == 200
    assert res_revoke.json()["phoneExemption"]["isExempt"] is False


@pytest.mark.asyncio
async def test_classroom_crud_and_overview(async_client: AsyncClient):
    """Verify classroom cohort creation, listing, updating, overview stats, and archiving."""
    suffix = uuid.uuid4().hex[:6]
    teacher_id = f"usr_tea_cls_{suffix}"
    org_id = f"org_{suffix}"
    teacher_token = create_access_token(
        teacher_id, f"tea_{suffix}@test.com", "teacher", organization_id=org_id
    )
    headers = {"Authorization": f"Bearer {teacher_token}"}

    # 1. Create Classroom
    create_payload = {
        "name": f"IELTS Masterclass 7.5 {suffix}",
        "roomNumber": "Lab 3B",
        "schedule": "Monday / Wednesday 10:00 - 12:00",
        "description": "Intensive Academic reading and writing preparation",
    }
    res_create = await async_client.post(
        "/api/v1/teacher/classes",
        json=create_payload,
        headers=headers,
    )
    assert res_create.status_code == 201
    cls_data = res_create.json()["classroom"]
    class_id = cls_data["_id"]
    assert cls_data["name"] == create_payload["name"]
    assert cls_data["teacherId"] == teacher_id
    assert cls_data["status"] == "active"

    # 2. List Teacher Classrooms
    res_list = await async_client.get("/api/v1/teacher/classes", headers=headers)
    assert res_list.status_code == 200
    classes = res_list.json()["classes"]
    match = [c for c in classes if c["_id"] == class_id]
    assert len(match) == 1
    assert match[0]["activeMembersCount"] == 0
    assert match[0]["pendingRequestsCount"] == 0

    # 3. Retrieve Classroom Overview
    res_overview = await async_client.get(
        f"/api/v1/teacher/classes/{class_id}/overview", headers=headers
    )
    assert res_overview.status_code == 200
    overview = res_overview.json()["overview"]
    assert overview["class"]["_id"] == class_id
    assert overview["activeMembersCount"] == 0

    # 4. Update Classroom
    res_update = await async_client.put(
        f"/api/v1/teacher/classes/{class_id}",
        json={"name": f"IELTS Masterclass 8.0 {suffix}", "roomNumber": "Lab 4A"},
        headers=headers,
    )
    assert res_update.status_code == 200
    assert res_update.json()["classroom"]["name"] == f"IELTS Masterclass 8.0 {suffix}"

    # 5. Archive Classroom
    res_archive = await async_client.delete(f"/api/v1/teacher/classes/{class_id}", headers=headers)
    assert res_archive.status_code == 200
    assert "deactivated" in res_archive.json()["message"].lower()

    # Verify status is updated to archived
    res_archived = await async_client.get(f"/api/v1/teacher/classes/{class_id}", headers=headers)
    assert res_archived.status_code == 200
    assert res_archived.json()["classroom"]["status"] == "archived"


@pytest.mark.asyncio
async def test_enrollment_lifecycle_and_duplicate_suppression(async_client: AsyncClient):
    """Verify classroom invitation, acceptance, duplicate blocking, and leaving flow."""
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:6]
    org_id = f"org_enr_{suffix}"
    teacher_id = f"usr_tea_enr_{suffix}"
    student_id = f"usr_stu_enr_{suffix}"
    student_email = f"stu_enr_{suffix}@test.com"

    # Seed student in database
    await db["users"].insert_one(
        {
            "_id": student_id,
            "email": student_email,
            "fullName": f"Bob Student {suffix}",
            "role": "student",
            "organizationId": org_id,
            "createdAt": datetime.now(UTC),
        }
    )

    teacher_token = create_access_token(
        teacher_id, f"tea_{suffix}@test.com", "teacher", organization_id=org_id
    )
    student_token = create_access_token(
        student_id, student_email, "student", organization_id=org_id
    )

    # 1. Teacher creates class
    res_class = await async_client.post(
        "/api/v1/teacher/classes",
        json={"name": f"Grammar & Lexicon {suffix}"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert res_class.status_code == 201
    class_id = res_class.json()["classroom"]["_id"]

    # 2. Teacher invites student by email
    res_invite = await async_client.post(
        f"/api/v1/teacher/classes/{class_id}/invite",
        json={"email": student_email},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert res_invite.status_code == 200

    # 3. Verify pending request visible in classroom students list
    res_students = await async_client.get(
        f"/api/v1/teacher/classes/{class_id}/students",
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert res_students.status_code == 200
    pending_list = res_students.json()["pendingRequests"]
    assert len(pending_list) == 1
    req_id = pending_list[0]["_id"]

    # 4. Student accepts join request
    res_respond = await async_client.post(
        f"/api/v1/student/class-join-requests/{req_id}/respond",
        json={"action": "accept"},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert res_respond.status_code == 200

    # 5. Verify student has 1 active membership
    res_mems = await async_client.get(
        "/api/v1/student/classes/memberships",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert res_mems.status_code == 200
    mems = res_mems.json()["memberships"]
    assert len(mems) == 1
    assert mems[0]["classId"] == class_id

    # 6. Verify duplicate enrollment rejection:
    # Teacher creates a second class and attempts to invite the same already-enrolled student
    res_class2 = await async_client.post(
        "/api/v1/teacher/classes",
        json={"name": f"Writing Intensive {suffix}"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    class2_id = res_class2.json()["classroom"]["_id"]
    res_dup = await async_client.post(
        f"/api/v1/teacher/classes/{class2_id}/invite",
        json={"email": student_email},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert res_dup.status_code == 409

    # 7. Student leaves first class
    res_leave = await async_client.post(
        f"/api/v1/student/classes/{class_id}/leave",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert res_leave.status_code == 200

    # Student memberships is now empty
    res_mems_after = await async_client.get(
        "/api/v1/student/classes/memberships",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert len(res_mems_after.json()["memberships"]) == 0


@pytest.mark.asyncio
async def test_cross_tenant_enrollment_protection(async_client: AsyncClient):
    """Verify students cannot be invited into a classroom outside their organization."""
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:6]
    org_a = f"org_alpha_{suffix}"
    org_b = f"org_beta_{suffix}"
    teacher_id = f"usr_tea_{suffix}"
    student_id = f"usr_stu_b_{suffix}"
    student_email = f"stu_org_b_{suffix}@test.com"

    # Seed student belonging to Org B
    await db["users"].insert_one(
        {
            "_id": student_id,
            "email": student_email,
            "fullName": f"Foreign Student {suffix}",
            "role": "student",
            "organizationId": org_b,
            "createdAt": datetime.now(UTC),
        }
    )

    teacher_token = create_access_token(
        teacher_id, f"tea_{suffix}@test.com", "teacher", organization_id=org_a
    )

    # Teacher creates class in Org A
    res_class = await async_client.post(
        "/api/v1/teacher/classes",
        json={"name": f"Org A Exclusive Class {suffix}"},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert res_class.status_code == 201
    class_id = res_class.json()["classroom"]["_id"]

    # Teacher attempts to invite student from Org B -> Must be rejected with 403 Forbidden
    res_invite = await async_client.post(
        f"/api/v1/teacher/classes/{class_id}/invite",
        json={"email": student_email},
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert res_invite.status_code == 403
    err_body = res_invite.json()
    err_code = err_body.get("error", {}).get("code") or err_body.get("code", "")
    assert err_code == "CROSS_TENANT_ENROLLMENT_DENIED"


@pytest.mark.asyncio
async def test_classroom_assignments_flow(async_client: AsyncClient):
    """Verify classroom assignment creation, teacher list, and student assignment delivery."""
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:6]
    teacher_id = f"usr_tea_asg_{suffix}"
    student_id = f"usr_stu_asg_{suffix}"
    student_email = f"stu_asg_{suffix}@test.com"

    # Seed student and enrollment directly
    await db["users"].insert_one(
        {
            "_id": student_id,
            "email": student_email,
            "fullName": f"Enrolled Student {suffix}",
            "role": "student",
            "createdAt": datetime.now(UTC),
        }
    )

    teacher_token = create_access_token(teacher_id, f"tea_{suffix}@test.com", "teacher")
    student_token = create_access_token(student_id, student_email, "student")
    t_headers = {"Authorization": f"Bearer {teacher_token}"}
    s_headers = {"Authorization": f"Bearer {student_token}"}

    # 1. Teacher creates class
    res_class = await async_client.post(
        "/api/v1/teacher/classes",
        json={"name": f"Writing Task 2 Workshop {suffix}"},
        headers=t_headers,
    )
    class_id = res_class.json()["classroom"]["_id"]

    # 2. Enroll student in class
    await db["class_memberships"].insert_one(
        {
            "classId": class_id,
            "teacherId": teacher_id,
            "studentId": student_id,
            "status": "active",
            "joinedAt": datetime.now(UTC),
            "createdAt": datetime.now(UTC),
        }
    )

    # 3. Teacher queries available homework units
    res_units = await async_client.get(
        f"/api/v1/teacher/classes/{class_id}/homework-units",
        headers=t_headers,
    )
    assert res_units.status_code == 200
    assert "units" in res_units.json()
    assert res_units.json()["class"]["_id"] == class_id

    # 4. Teacher creates assignment for the class
    due = (datetime.now(UTC) + timedelta(days=5)).isoformat()
    assign_payload = {
        "title": f"Opinion Essay: Climate Policy {suffix}",
        "instructions": "Write at least 250 words discussing governmental environmental policy.",
        "assignmentType": "writing_task2_opinion",
        "dueAt": due,
        "status": "published",
    }
    res_asg = await async_client.post(
        f"/api/v1/teacher/classes/{class_id}/assignments",
        json=assign_payload,
        headers=t_headers,
    )
    assert res_asg.status_code == 201
    asg = res_asg.json()["assignment"]
    assert asg["title"] == assign_payload["title"]
    assert asg["classId"] == class_id

    # 5. Teacher lists class assignments
    res_t_list = await async_client.get(
        f"/api/v1/teacher/classes/{class_id}/assignments",
        headers=t_headers,
    )
    assert res_t_list.status_code == 200
    assert len(res_t_list.json()["assignments"]) >= 1

    # 6. Enrolled student fetches assignments -> sees the assignment
    res_s_list = await async_client.get(
        "/api/v1/students/me/assignments",
        headers=s_headers,
    )
    assert res_s_list.status_code == 200
    s_assignments = res_s_list.json()["assignments"]
    assert any(a["_id"] == asg["_id"] for a in s_assignments)

    # 7. Non-enrolled student fetches assignments -> empty list
    other_student_token = create_access_token(
        f"usr_other_{suffix}", f"other_{suffix}@test.com", "student"
    )
    res_other = await async_client.get(
        "/api/v1/students/me/assignments",
        headers={"Authorization": f"Bearer {other_student_token}"},
    )
    assert res_other.status_code == 200
    assert len(res_other.json()["assignments"]) == 0


@pytest.mark.asyncio
async def test_study_activity_recording_and_heatmaps(async_client: AsyncClient):
    """Verify study activity event recording and heatmap rollups."""
    suffix = uuid.uuid4().hex[:6]
    student_id = f"usr_stu_act_{suffix}"
    student_email = f"stu_act_{suffix}@test.com"
    token = create_access_token(student_id, student_email, "student")
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Record educational activity event
    event_payload = {
        "eventType": "reading_practice_completed",
        "sourceResourceType": "reading_test",
        "sourceResourceId": f"test_passage_{suffix}",
        "durationMinutes": 35,
        "metadata": {"score": 34, "total": 40},
    }
    res_event1 = await async_client.post(
        "/api/v1/students/me/study-activity/events",
        json=event_payload,
        headers=headers,
    )
    assert res_event1.status_code == 201
    evt1 = res_event1.json()["event"]
    assert evt1["eventType"] == "reading_practice_completed"
    assert evt1["durationMinutes"] == 35

    # 2. Duplicate suppression test: identical event within 5 minutes returns existing event
    res_event2 = await async_client.post(
        "/api/v1/students/me/study-activity/events",
        json=event_payload,
        headers=headers,
    )
    assert res_event2.status_code in (200, 201)
    evt2 = res_event2.json()["event"]
    assert evt2["_id"] == evt1["_id"]

    # 3. Retrieve student study activity heatmap
    res_heatmap = await async_client.get(
        "/api/v1/students/me/study-activity/heatmap?daysBack=30",
        headers=headers,
    )
    assert res_heatmap.status_code == 200
    hm = res_heatmap.json()
    assert hm["totalMinutes"] >= 35
    assert hm["activeDaysCount"] >= 1
    today_str = datetime.now(UTC).strftime("%Y-%m-%d")
    today_entry = next((d for d in hm["heatmap"] if d["date"] == today_str), None)
    assert today_entry is not None
    assert today_entry["minutesSpent"] >= 35

    # 4. Verify legacy compatibility endpoint /api/v1/users/me/heatmap
    res_legacy = await async_client.get("/api/v1/users/me/heatmap", headers=headers)
    assert res_legacy.status_code == 200
    assert res_legacy.json()["totalMinutes"] >= 35


@pytest.mark.asyncio
async def test_educational_authorization_and_ownership(async_client: AsyncClient):
    """Verify role gates and teacher object ownership boundaries."""
    suffix = uuid.uuid4().hex[:6]
    student_token = create_access_token(f"stu_{suffix}", f"stu_{suffix}@test.com", "student")
    teacher1_token = create_access_token(f"t1_{suffix}", f"t1_{suffix}@test.com", "teacher")
    teacher2_token = create_access_token(f"t2_{suffix}", f"t2_{suffix}@test.com", "teacher")

    # 1. Student attempting teacher operations -> 403 Forbidden
    res_stu_create = await async_client.post(
        "/api/v1/teacher/classes",
        json={"name": "Hacker Class"},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert res_stu_create.status_code == 403

    res_stu_exempt = await async_client.patch(
        "/api/v1/teacher/students/any@test.com/phone-exemption",
        json={"mode": "permanent_7d"},
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert res_stu_exempt.status_code == 403

    # 2. Teacher 1 creates class
    res_create = await async_client.post(
        "/api/v1/teacher/classes",
        json={"name": f"Teacher 1 Class {suffix}"},
        headers={"Authorization": f"Bearer {teacher1_token}"},
    )
    class_id = res_create.json()["classroom"]["_id"]

    # Teacher 2 attempting to modify Teacher 1's class -> 403 Forbidden
    res_t2_update = await async_client.put(
        f"/api/v1/teacher/classes/{class_id}",
        json={"name": "Tampered Class Name"},
        headers={"Authorization": f"Bearer {teacher2_token}"},
    )
    assert res_t2_update.status_code == 403

    # Teacher 2 attempting to archive Teacher 1's class -> 403 Forbidden
    res_t2_del = await async_client.delete(
        f"/api/v1/teacher/classes/{class_id}",
        headers={"Authorization": f"Bearer {teacher2_token}"},
    )
    assert res_t2_del.status_code == 403
