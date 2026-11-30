import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient

from app.core.security import create_access_token
from app.infrastructure.database import db_manager


@pytest.mark.asyncio
async def test_student_dashboard_baseline(async_client: AsyncClient):
    """Test GET /api/v1/students/me/dashboard baseline for an unenrolled student."""
    suffix = uuid.uuid4().hex[:6]
    student_id = f"usr_stu_dash_{suffix}"
    student_email = f"student_{suffix}@test.com"
    token = create_access_token(student_id, student_email, "student")
    headers = {"Authorization": f"Bearer {token}"}

    res = await async_client.get("/api/v1/students/me/dashboard", headers=headers)
    assert res.status_code == 200
    data = res.json()

    # Verify modern contract fields
    assert "stats" in data
    assert data["stats"]["studyStreakDays"] == 0
    assert data["stats"]["totalMinutesStudied"] == 0
    assert data["stats"]["bandScore"] == 0.0
    assert data["stats"]["testsCompleted"] == 0
    assert data["activeClass"] is None
    assert isinstance(data["todayTasks"], list)
    assert "recentAttempts" in data
    assert data["recentAttempts"]["count"] == 0
    assert data["recentAttempts"]["items"] == []

    # Verify legacy compatible fields
    assert "profile" in data
    assert data["profile"]["email"] == student_email
    assert data["profile"]["targetBandScore"] == 6.5
    assert "dailyTasks" in data
    assert "units" in data["dailyTasks"]
    assert "heatmap" in data
    assert isinstance(data["heatmap"]["entries"], list)
    assert "analyticsSummary" in data
    assert "fetchedAt" in data


@pytest.mark.asyncio
async def test_student_dashboard_with_enrolled_class_and_completed_attempt(
    async_client: AsyncClient,
):
    """Test dashboard aggregation when student has active classroom, study activity, and attempts."""
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:6]
    student_id = f"usr_stu_active_{suffix}"
    student_email = f"stu_active_{suffix}@test.com"
    org_id = f"org_{suffix}"
    teacher_id = f"usr_tea_{suffix}"
    class_id = f"cls_{suffix}"

    # 1. Seed Teacher user
    await db["users"].insert_one(
        {
            "_id": teacher_id,
            "email": f"teacher_{suffix}@test.com",
            "fullName": f"Teacher Jane {suffix}",
            "role": "teacher",
            "organizationId": org_id,
            "isActive": True,
            "createdAt": datetime.now(UTC),
            "updatedAt": datetime.now(UTC),
        }
    )

    # 2. Seed Classroom
    await db["classes"].insert_one(
        {
            "_id": class_id,
            "organizationId": org_id,
            "teacherId": teacher_id,
            "name": f"IELTS Masterclass {suffix}",
            "status": "active",
            "createdAt": datetime.now(UTC),
            "updatedAt": datetime.now(UTC),
        }
    )

    # 3. Seed active Enrollment
    await db["class_memberships"].insert_one(
        {
            "_id": f"mem_{suffix}",
            "classId": class_id,
            "teacherId": teacher_id,
            "studentId": student_id,
            "organizationId": org_id,
            "status": "active",
            "joinedAt": datetime.now(UTC),
            "updatedAt": datetime.now(UTC),
        }
    )

    # 4. Record study activity for today
    today_str = datetime.now(UTC).strftime("%Y-%m-%d")
    await db["study_activities"].insert_one(
        {
            "_id": f"act_{suffix}",
            "studentId": student_id,
            "organizationId": org_id,
            "eventType": "listening_practice",
            "sourceResourceType": "listening_test",
            "sourceResourceId": "test_1",
            "durationMinutes": 45,
            "date": today_str,
            "occurredAt": datetime.now(UTC),
            "createdAt": datetime.now(UTC),
        }
    )

    # 5. Complete an examination attempt
    attempt_id = f"att_{suffix}"
    await db["examination_attempts"].insert_one(
        {
            "_id": attempt_id,
            "studentId": student_id,
            "organizationId": org_id,
            "testId": "lc_cambridge_10_test_1",
            "testTitle": "Cambridge 10 Test 1",
            "section": "listening",
            "status": "submitted",
            "attemptNumber": 1,
            "durationSeconds": 1800,
            "gracePeriodSeconds": 120,
            "startedAt": datetime.now(UTC),
            "expiresAt": datetime.now(UTC) + timedelta(seconds=1800),
            "submittedAt": datetime.now(UTC),
            "submitReason": "manual",
            "savedAnswers": {"q1": "Ardleigh"},
            "questionSnapshot": [],
            "evaluation": {
                "rawScore": 30,
                "totalQuestions": 40,
                "percentage": 75,
                "bandScore": 7.0,
                "results": [],
            },
            "createdAt": datetime.now(UTC),
            "updatedAt": datetime.now(UTC),
        }
    )

    # 6. Request dashboard
    token = create_access_token(student_id, student_email, "student", org_id)
    headers = {"Authorization": f"Bearer {token}"}
    res = await async_client.get("/api/v1/students/me/dashboard", headers=headers)
    assert res.status_code == 200
    data = res.json()

    # Active classroom assertions
    assert data["activeClass"] is not None
    assert data["activeClass"]["id"] == class_id
    assert data["activeClass"]["name"] == f"IELTS Masterclass {suffix}"
    assert data["activeClass"]["teacherName"] == f"Teacher Jane {suffix}"

    # Stats assertions
    assert data["stats"]["studyStreakDays"] == 1
    assert data["stats"]["totalMinutesStudied"] >= 45
    assert data["stats"]["testsCompleted"] == 1
    assert data["stats"]["bandScore"] == 7.0

    # Recent attempts assertions
    assert data["recentAttempts"]["count"] == 1
    recent = data["recentAttempts"]["items"][0]
    assert recent["id"] == attempt_id
    assert recent["testTitle"] == "Cambridge 10 Test 1"
    assert recent["band"] == 7.0
    assert recent["score"] == 30
    assert "Band 7.0" in recent["detail"]
    assert recent["to"] == f"/student/examinations/{attempt_id}/results"
    recent_endpoint = await async_client.get(
        "/api/v1/students/me/task-attempts/recent-completed", headers=headers
    )
    assert recent_endpoint.status_code == 200
    assert recent_endpoint.json() == data["recentAttempts"]
    filtered = await async_client.get(
        "/api/v1/students/me/task-attempts/recent-completed",
        headers=headers,
        params={"attemptCategory": "daily"},
    )
    assert filtered.status_code == 200
    assert filtered.json() == {"count": 0, "items": []}


@pytest.mark.asyncio
async def test_student_dashboard_sub_endpoints_and_authorization(async_client: AsyncClient):
    """Test /me/daily-tasks, /me/task-attempts/recent-completed, and role guards."""
    suffix = uuid.uuid4().hex[:6]
    student_id = f"usr_stu_sub_{suffix}"
    student_email = f"stu_sub_{suffix}@test.com"
    student_token = create_access_token(student_id, student_email, "student")
    student_headers = {"Authorization": f"Bearer {student_token}"}

    # 1. Daily tasks endpoint
    res_tasks = await async_client.get("/api/v1/students/me/daily-tasks", headers=student_headers)
    assert res_tasks.status_code == 200
    tasks_data = res_tasks.json()
    assert "units" in tasks_data

    # 2. Recent completed task attempts endpoint
    res_recent = await async_client.get(
        "/api/v1/students/me/task-attempts/recent-completed?limit=5",
        headers=student_headers,
    )
    assert res_recent.status_code == 200
    recent_data = res_recent.json()
    assert "items" in recent_data
    assert "count" in recent_data

    # 3. Unauthorized access without token
    res_unauth = await async_client.get("/api/v1/students/me/dashboard")
    assert res_unauth.status_code == 401

    # 4. Forbidden access for teacher role
    teacher_token = create_access_token(f"tea_{suffix}", f"tea_{suffix}@test.com", "teacher")
    teacher_headers = {"Authorization": f"Bearer {teacher_token}"}
    res_forbidden = await async_client.get("/api/v1/students/me/dashboard", headers=teacher_headers)
    assert res_forbidden.status_code == 403


@pytest.mark.asyncio
async def test_student_dashboard_in_flight_starvation_prevention(async_client: AsyncClient):
    """Regression test for DASH-01: Ensure in-flight attempts do not starve completed attempts in dashboard."""
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:6]
    student_id = f"usr_stu_starve_{suffix}"
    student_email = f"stu_starve_{suffix}@test.com"

    # 1. Seed 2 completed attempts (older createdAt, but completed)
    for i in range(1, 3):
        await db["examination_attempts"].insert_one(
            {
                "_id": f"att_done_{suffix}_{i}",
                "studentId": student_id,
                "testId": f"lc_test_{i}",
                "testTitle": f"Listening Test {i}",
                "section": "listening",
                "status": "submitted",
                "attemptNumber": 1,
                "durationSeconds": 1800,
                "startedAt": datetime.now(UTC) - timedelta(days=2, hours=i),
                "submittedAt": datetime.now(UTC) - timedelta(days=2, hours=i - 1),
                "evaluation": {
                    "rawScore": 32,
                    "totalQuestions": 40,
                    "percentage": 80,
                    "bandScore": 7.5,
                    "results": [],
                },
                "createdAt": datetime.now(UTC) - timedelta(days=2, hours=i),
                "updatedAt": datetime.now(UTC) - timedelta(days=2, hours=i - 1),
            }
        )

    # 2. Seed 25 in-progress/abandoned attempts (newer createdAt)
    for i in range(1, 26):
        await db["examination_attempts"].insert_one(
            {
                "_id": f"att_prog_{suffix}_{i}",
                "studentId": student_id,
                "testId": f"lc_test_prog_{i}",
                "testTitle": f"In-Progress Test {i}",
                "section": "listening",
                "status": "in_progress",
                "attemptNumber": 1,
                "durationSeconds": 1800,
                "startedAt": datetime.now(UTC) - timedelta(minutes=i * 10),
                "submittedAt": None,
                "evaluation": None,
                "createdAt": datetime.now(UTC) - timedelta(minutes=i * 10),
                "updatedAt": datetime.now(UTC) - timedelta(minutes=i * 10),
            }
        )

    token = create_access_token(student_id, student_email, "student")
    headers = {"Authorization": f"Bearer {token}"}

    res = await async_client.get("/api/v1/students/me/dashboard", headers=headers)
    assert res.status_code == 200
    data = res.json()

    # CRITICAL: Completed attempts must not be starved by the 25 newer in-progress attempts!
    assert data["stats"]["testsCompleted"] == 2
    assert data["stats"]["bandScore"] == 7.5
    assert data["recentAttempts"]["count"] == 2
    assert len(data["recentAttempts"]["items"]) == 2
    assert data["recentAttempts"]["items"][0]["band"] == 7.5
