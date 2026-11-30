import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from bson import ObjectId
from httpx import AsyncClient
from pytest import raises

from app.core.security import create_access_token
from app.infrastructure.database import db_manager
from app.modules.assignments.infrastructure.repositories import PyMongoStudentUnitProgressRepository


def auth(user_id: str, role: str, org: str | None = None) -> dict[str, str]:
    token = create_access_token(user_id, f"{user_id}@test.com", role, org)
    return {"Authorization": f"Bearer {token}"}


async def test_class_search_only_returns_active_students_in_the_classroom_tenant(
    async_client: AsyncClient,
):
    suffix = uuid4().hex
    tenant, other_tenant, class_id, neighbor = (ObjectId() for _ in range(4))
    teacher_id = f"teacher-{suffix}"
    member, pending, busy, free, foreign, inactive = (ObjectId() for _ in range(6))
    now = datetime(2026, 2, 3, tzinfo=UTC)
    db = db_manager.get_database()
    await db["classes"].insert_many(
        [
            {
                "_id": class_id,
                "teacherId": teacher_id,
                "organizationId": tenant,
                "name": "IELTS",
                "status": "active",
                "createdAt": now,
                "updatedAt": now,
            },
            {
                "_id": neighbor,
                "teacherId": f"neighbor-{suffix}",
                "organizationId": tenant,
                "name": "IELTS Evening",
                "status": "active",
            },
        ]
    )
    await db["users"].insert_many(
        [
            {
                "_id": user_id,
                "role": "student",
                "email": f"{label}-{suffix}@example.com",
                "fullName": f"{suffix} {label}",
                "organization_id" if user_id == free else "organizationId": org,
                "is_active" if user_id == free else "isActive": active,
            }
            for user_id, label, org, active in (
                (member, "Member", tenant, True),
                (pending, "Pending", None, True),
                (busy, "Busy", tenant, True),
                (free, "Free (IELTS)", str(tenant), True),
                (foreign, "Foreign", other_tenant, True),
                (inactive, "Inactive", tenant, False),
            )
        ]
    )
    await db["organization_memberships"].insert_one(
        {"organization_id": tenant, "user_id": pending, "role": "student", "status": "active"}
    )
    await db["class_memberships"].insert_many(
        [
            {"classId": class_id, "studentId": str(member), "status": "active"},
            {"classId": str(neighbor), "studentId": busy, "status": "active"},
        ]
    )
    request_id = ObjectId()
    await db["class_join_requests"].insert_one(
        {"_id": request_id, "classId": str(class_id), "studentId": pending, "status": "pending"}
    )
    path = f"/api/v1/teacher/classes/{class_id}/students/search"
    headers = auth(teacher_id, "teacher", str(tenant))
    response = await async_client.get(path, headers=headers, params={"q": suffix.upper()})
    assert response.status_code == 200
    result = response.json()
    assert result["class"]["_id"] == str(class_id)
    assert result["class"]["createdAt"] == "2026-02-03T00:00:00.000Z"
    assert [row["studentId"] for row in result["inClass"]] == [str(member)]
    rows = {row["studentId"]: row for row in result["others"]}
    assert set(rows) == {str(pending), str(busy), str(free)}
    assert rows[str(pending)]["pendingRequestId"] == str(request_id)
    assert rows[str(pending)]["canInvite"] is False
    assert rows[str(busy)]["assignedClassName"] == "IELTS Evening"
    assert rows[str(busy)]["assignedElsewhere"] is True
    assert rows[str(free)]["canInvite"] is True

    literal = await async_client.get(path, headers=headers, params={"q": "("})
    assert [row["studentId"] for row in literal.json()["others"]] == [str(free)]
    outsider = await async_client.get(
        path, headers=auth(f"outsider-{suffix}", "teacher", str(tenant))
    )
    assert outsider.status_code == 404
    wrong_tenant = await async_client.get(
        path, headers=auth(teacher_id, "teacher", str(other_tenant))
    )
    assert wrong_tenant.status_code == 404
    legacy_class = ObjectId()
    await db["classes"].insert_one(
        {"_id": legacy_class, "teacherId": teacher_id, "status": "active"}
    )
    legacy = await async_client.get(
        f"/api/v1/teacher/classes/{legacy_class}/students/search",
        headers=auth(teacher_id, "teacher"),
        params={"q": suffix},
    )
    assert legacy.status_code == 200
    assert legacy.json()["others"] == []
    assert (
        await async_client.get(path, headers=auth(f"student-{suffix}", "student"))
    ).status_code == 403


async def test_teacher_student_progress_preserves_legacy_shape_and_checks_access(
    async_client: AsyncClient,
):
    db = db_manager.get_database()
    tenant, class_id, teacher, student, empty, removed, other_class_student, wrong_teacher = (
        ObjectId() for _ in range(8)
    )
    now = datetime(2026, 2, 3, tzinfo=UTC)
    await db["users"].insert_one({"_id": teacher, "role": "teacher", "organizationId": tenant})
    await db["classes"].insert_one(
        {"_id": class_id, "teacherId": teacher, "organizationId": tenant}
    )
    await db["class_memberships"].insert_many(
        [
            {
                "classId": class_id,
                "teacherId": str(teacher),
                "studentId": student,
                "status": "active",
            },
            {
                "classId": str(class_id),
                "teacherId": teacher,
                "studentId": str(empty),
                "status": "active",
            },
            {
                "classId": class_id,
                "teacherId": str(teacher),
                "studentId": removed,
                "status": "removed",
            },
            {
                "classId": ObjectId(),
                "teacherId": str(teacher),
                "studentId": other_class_student,
                "status": "active",
            },
            {
                "classId": class_id,
                "teacherId": ObjectId(),
                "studentId": wrong_teacher,
                "status": "active",
            },
        ]
    )
    unit_id = ObjectId()
    await db["student_unit_progress"].insert_many(
        [
            {"studentUserId": student, "unitId": "unit-three", "unitOrder": 2, "updatedAt": now},
            {
                "studentUserId": str(student),
                "unitId": "unit-two",
                "unitOrder": 1,
                "updatedAt": now - timedelta(days=1),
            },
            {
                "_id": unit_id,
                "__v": 0,
                "studentUserId": str(student),
                "unitId": "unit-one",
                "unitOrder": 1,
                "updatedAt": now,
                "latestBand": 6.5,
                "calendarAvailableAt": None,
                "completedTaskRefs": [
                    {"taskType": "reading", "taskRefId": "passage", "completedAt": now}
                ],
                "attempts": [
                    {"attemptNumber": 1, "submittedAt": now, "taskAttemptIds": ["attempt-one"]}
                ],
                "internalField": "excluded",
            },
            {"studentUserId": str(removed), "unitId": "private", "unitOrder": 1},
        ]
    )
    path = f"/api/v1/teacher/classes/{class_id}/students"
    headers = auth(str(teacher), "teacher", str(tenant))
    response = await async_client.get(f"{path}/{student}/progress", headers=headers)
    assert response.status_code == 200
    result = response.json()
    assert result["studentId"] == str(student)
    assert result["count"] == 3
    assert [unit["unitId"] for unit in result["units"]] == ["unit-one", "unit-two", "unit-three"]
    assert result["units"][0] == {
        "_id": str(unit_id),
        "__v": 0,
        "studentUserId": str(student),
        "unitId": "unit-one",
        "unitOrder": 1,
        "updatedAt": "2026-02-03T00:00:00.000Z",
        "latestBand": 6.5,
        "calendarAvailableAt": None,
        "completedTaskRefs": [
            {
                "taskType": "reading",
                "taskRefId": "passage",
                "completedAt": "2026-02-03T00:00:00.000Z",
            }
        ],
        "attempts": [
            {
                "attemptNumber": 1,
                "submittedAt": "2026-02-03T00:00:00.000Z",
                "taskAttemptIds": ["attempt-one"],
            }
        ],
    }
    assert (await async_client.get(f"{path}/{empty}/progress", headers=headers)).json() == {
        "studentId": str(empty),
        "count": 0,
        "units": [],
    }
    for denied_student, denied_headers in (
        (removed, headers),
        (other_class_student, headers),
        (wrong_teacher, headers),
        (student, auth(str(teacher), "teacher", str(ObjectId()))),
        (student, auth(f"outsider-{uuid4().hex}", "teacher", str(tenant))),
    ):
        denied = await async_client.get(f"{path}/{denied_student}/progress", headers=denied_headers)
        assert denied.status_code == 403
        assert denied.json() == {"message": "Student is not an active member of this class."}
    assert (await async_client.get(f"{path}/{student}/progress")).status_code == 401
    assert (
        await async_client.get(
            f"{path}/{student}/progress", headers=auth(f"student-{uuid4().hex}", "student")
        )
    ).status_code == 403


async def test_daily_completion_is_idempotent_and_updates_teacher_progress(
    async_client: AsyncClient,
):
    db = db_manager.get_database()
    tenant, class_id, student, unit, next_unit, graded_id = (ObjectId() for _ in range(6))
    teacher = f"teacher-{uuid4().hex}"
    email = f"{student}@example.com"
    now = datetime.now(UTC)
    reading = {"taskType": "reading", "taskRefId": f"reading-{student}", "order": 1}
    listening = {"taskType": "listening", "taskRefId": f"listening-{student}", "order": 2}
    later = {"taskType": "reading", "taskRefId": f"later-{student}", "order": 1}
    await db["users"].insert_one(
        {
            "_id": student,
            "email": email,
            "role": "student",
            "isActive": True,
            "organizationId": tenant,
            "createdAt": now - timedelta(days=2),
        }
    )
    await db["classes"].insert_one(
        {"_id": class_id, "teacherId": teacher, "organizationId": tenant, "status": "active"}
    )
    await db["class_memberships"].insert_one(
        {"classId": class_id, "teacherId": teacher, "studentId": str(student), "status": "active"}
    )
    await db["daily_task_units"].insert_many(
        [
            {
                "_id": unit,
                "title": "First unit",
                "order": 1,
                "status": "published",
                "tasks": [reading, listening],
            },
            {
                "_id": next_unit,
                "title": "Next unit",
                "order": 2,
                "status": "published",
                "tasks": [later],
            },
        ]
    )
    path = "/api/v1/students/me/daily-tasks/tasks/complete"
    headers = auth(str(student), "student", str(tenant))
    student_query = {"studentUserId": str(student), "attemptCategory": "daily"}
    try:
        assert (await async_client.post(path, headers=headers, json={})).status_code == 400
        assert (
            await async_client.post(path, headers=headers, json={**reading, "taskRefId": "missing"})
        ).status_code == 404
        locked = await async_client.post(path, headers=headers, json=later)
        assert locked.status_code == 403
        assert locked.json() == {"message": "Complete First unit to unlock"}
        assert (await async_client.post(path, json=reading)).status_code == 401
        assert (
            await async_client.post(path, headers=auth(teacher, "teacher"), json=reading)
        ).status_code == 403
        assert await db["student_task_attempts"].count_documents(student_query) == 0

        with patch.object(
            PyMongoStudentUnitProgressRepository,
            "save_daily_progress",
            AsyncMock(side_effect=RuntimeError("simulated progress write failure")),
        ):
            with raises(RuntimeError, match="simulated progress write failure"):
                await async_client.post(path, headers=headers, json=reading)
        saved = await db["student_task_attempts"].find_one(student_query)
        assert saved["taskRefId"] == reading["taskRefId"]
        assert await db["student_unit_progress"].find_one({"studentUserId": str(student)}) is None

        responses = await asyncio.gather(
            *[
                async_client.post(
                    path,
                    headers=headers,
                    json={**task, "score": {"band": 9}, "studentUserId": str(ObjectId())},
                )
                for task in (reading, listening, reading, reading, listening)
            ]
        )
        assert all(response.status_code == 200 for response in responses)
        payloads = [response.json() for response in responses]
        for task_type in ("reading", "listening"):
            assert (
                len(
                    {
                        item["attempt"]["id"]
                        for item in payloads
                        if item["completedTask"]["taskType"] == task_type
                    }
                )
                == 1
            )
        assert all(item["attempt"]["score"]["band"] == 0 for item in payloads)
        assert all(
            item["attempt"]["id"] == str(saved["_id"])
            for item in payloads
            if item["completedTask"]["taskType"] == "reading"
        )
        assert await db["student_task_attempts"].count_documents(student_query) == 2
        progress_query = {"studentUserId": str(student), "unitId": str(unit)}
        materialized = await db["student_unit_progress"].find_one(progress_query)
        assert materialized["materializedAttemptCount"] == 2
        assert materialized["status"] == "completed"
        assert materialized["attemptsCount"] == 1
        assert {task["taskRefId"] for task in materialized["completedTaskRefs"]} == {
            reading["taskRefId"],
            listening["taskRefId"],
        }
        assert set(materialized["attempts"][0]["taskAttemptIds"]) == {
            item["attempt"]["id"] for item in payloads
        }
        await PyMongoStudentUnitProgressRepository(db).save_daily_progress(
            str(student),
            email,
            [{"unitId": str(unit), "status": "locked"}],
            1,
        )
        assert (await db["student_unit_progress"].find_one(progress_query))["status"] == "completed"

        await db["student_task_attempts"].insert_one(
            {
                "_id": graded_id,
                **student_query,
                **later,
                "status": "completed",
                "attemptNumber": 1,
                "unitId": str(next_unit),
                "sourceType": "daily_unit",
                "score": {"band": 7.5},
                "submittedAt": now,
            }
        )
        reused = await async_client.post(path, headers=headers, json=later)
        assert reused.status_code == 200
        assert reused.json()["attempt"]["id"] == str(graded_id)
        assert reused.json()["attempt"]["score"]["band"] == 7.5
        assert await db["student_task_attempts"].count_documents(student_query) == 3
        teacher_progress = await async_client.get(
            f"/api/v1/teacher/classes/{class_id}/students/{student}/progress",
            headers=auth(teacher, "teacher", str(tenant)),
        )
        assert teacher_progress.status_code == 200
        assert {row["unitId"]: row["status"] for row in teacher_progress.json()["units"]} == {
            str(unit): "completed",
            str(next_unit): "completed",
        }
    finally:
        await db["daily_task_units"].delete_many({"_id": {"$in": [unit, next_unit]}})


async def test_daily_curriculum_replays_attempts_and_limits_teacher_access(
    async_client: AsyncClient,
):
    db = db_manager.get_database()
    tenant, class_id, student, first, second, third, fourth, draft = (ObjectId() for _ in range(8))
    teacher = f"teacher-{uuid4().hex}"
    email = f"{student}@example.com"
    now = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    started = now - timedelta(days=2)
    reading_ref, writing_ref, listening_ref = (
        f"reading/{student}",
        f"writing-{student}",
        f"listening-{student}",
    )
    reading = {"taskType": "reading", "taskRefId": reading_ref, "order": 1}
    writing = {"taskType": "writing_task1", "taskRefId": writing_ref, "order": 2}
    listening = {"taskType": "listening", "taskRefId": listening_ref}
    await db["users"].insert_one(
        {
            "_id": student,
            "email": email,
            "role": "student",
            "isActive": True,
            "organizationId": tenant,
            "createdAt": started,
        }
    )
    await db["classes"].insert_one(
        {"_id": class_id, "teacherId": teacher, "status": "active", "organizationId": tenant}
    )
    await db["class_memberships"].insert_one(
        {"classId": class_id, "teacherId": teacher, "studentId": str(student), "status": "active"}
    )
    await db["reading_tests"].insert_one({"_id": reading_ref, "title": "Reading topic"})
    await db["writing_task1_items"].insert_one(
        {"_id": writing_ref, "questionTopic": "Writing topic"}
    )
    await db["daily_task_units"].insert_many(
        [
            {
                "_id": unit,
                "title": title,
                "order": order,
                "status": status,
                "tasks": tasks,
                "createdAt": started,
            }
            for unit, title, order, status, tasks in [
                (first, "First", 1, "published", [writing, reading]),
                (second, "Second", 2, "published", [listening]),
                (third, "Third", 3, "published", [{**listening, "taskRefId": f"third-{student}"}]),
                (
                    fourth,
                    "Fourth",
                    4,
                    "published",
                    [{**listening, "taskRefId": f"fourth-{student}"}],
                ),
                (draft, "Draft", 5, "draft", [listening]),
            ]
        ]
    )
    await db["student_task_attempts"].insert_many(
        [
            {
                "studentUserId": str(student),
                **task,
                "attemptCategory": category,
                "status": status,
                "submittedAt": started + timedelta(minutes=minute),
                "score": score,
                "totalTimeSpentSeconds": seconds,
            }
            for task, minute, category, status, score, seconds in [
                (reading, 1, "daily", "completed", {"band": 6, "percentage": 70}, 180),
                (writing, 2, "daily", "completed", {"band": 6.5, "percentage": 80}, 120),
                (reading, 3, "daily", "completed", {"band": 7, "percentage": 90}, 240),
                (listening, 4, "additional", "completed", {"band": 9}, 60),
                (listening, 5, "daily", "in_progress", {"band": 9}, 60),
            ]
        ]
    )
    snapshot = {"studentUserId": str(student), "unitId": str(first), "status": "locked"}
    saved = await db["student_unit_progress"].insert_one(snapshot)
    try:
        own_path = "/api/v1/students/me/daily-tasks"
        email_path = f"/api/v1/students/{email.upper()}/daily-tasks"
        headers = auth(str(student), "student", str(tenant))
        result = await async_client.get(own_path, headers=headers)
        assert result.status_code == 200
        body = result.json()
        assert body["studentId"] == email
        units = {unit["unitId"]: unit for unit in body["units"]}
        assert str(draft) not in units
        completed = units[str(first)]
        assert completed["status"] == completed["statusRaw"] == "completed"
        assert completed["completedTasksCount"] == completed["attemptsCount"] == 2
        assert completed["attempts"][0]["band"] == 6.5
        assert completed["completedAt"] == completed["attempts"][0]["date"]
        assert completed["latestAttempt"]["breakdown"] == "R 7.0 / W1 6.5"
        assert completed["latestTimeSpentLabel"] == "6m"
        assert completed["latestScorePercent"] == 85
        assert [task["label"] for task in completed["tasks"]] == [
            "Reading: Reading topic",
            "Writing Task 1: Writing topic",
        ]
        assert (
            completed["tasks"][0]["to"]
            == f"/student/tests/reading/full/reading%2F{student}?mode=daily"
        )
        assert units[str(second)]["status"] == "today"
        assert units[str(second)]["tasks"][0]["status"] == "pending"
        assert units[str(third)]["lockHint"] == "Complete Second to unlock"
        assert units[str(fourth)]["lockHint"].startswith("Scheduled for ")
        assert not units[str(fourth)]["calendarEligible"]
        filtered = await async_client.get(
            own_path, headers=headers, params={"status": " COMPLETED "}
        )
        assert filtered.json()["units"] == [completed]
        assert (await async_client.get(email_path, headers=headers)).json() == body
        assert (
            await async_client.get(email_path, headers=auth(teacher, "teacher", str(tenant)))
        ).json() == body
        assert (
            await async_client.get(
                email_path, headers=auth(f"other-{teacher}", "teacher", str(tenant))
            )
        ).status_code == 404
        assert (
            await async_client.get(email_path, headers=auth(teacher, "teacher", str(ObjectId())))
        ).status_code == 404
        assert (
            await async_client.get(email_path, headers=auth(f"other-{student}", "student"))
        ).status_code == 403
        assert (await async_client.get(own_path)).status_code == 401
        persisted = await db["student_unit_progress"].find_one({"_id": saved.inserted_id})
        assert persisted == {**snapshot, "_id": saved.inserted_id}
    finally:
        await db["daily_task_units"].delete_many(
            {"_id": {"$in": [first, second, third, fourth, draft]}}
        )


async def test_classroom_homework_preserves_selection_and_scopes_student_results(
    async_client: AsyncClient,
):
    db = db_manager.get_database()
    tenant, class_id, finished, inactive, foreign, removed = (ObjectId() for _ in range(6))
    first, second, draft, owned_analysis, foreign_analysis = (ObjectId() for _ in range(5))
    teacher = f"teacher-{uuid4().hex}"
    headers = auth(teacher, "teacher", str(tenant))
    now = datetime(2026, 11, 30, 8, tzinfo=UTC)
    tasks = [
        {"taskType": "reading", "taskRefId": "passage"},
        {"taskType": "writing_task1", "taskRefId": "essay"},
    ]
    await db["classes"].insert_one(
        {"_id": class_id, "teacherId": teacher, "organizationId": tenant, "name": "IELTS"}
    )
    await db["users"].insert_many(
        [
            {
                "_id": student,
                "role": "student",
                "fullName": name,
                "email": f"{student}@example.com",
                "organizationId": org,
            }
            for student, name, org in [
                (finished, "Finished", tenant),
                (inactive, "No activity", tenant),
                (foreign, "Foreign", ObjectId()),
                (removed, "Removed", tenant),
            ]
        ]
    )
    await db["class_memberships"].insert_many(
        [
            {"classId": class_id, "teacherId": teacher, "studentId": str(student), "status": status}
            for student, status in [
                (finished, "active"),
                (inactive, "active"),
                (foreign, "active"),
                (removed, "removed"),
            ]
        ]
    )
    await db["daily_task_units"].insert_many(
        [
            {
                "_id": unit,
                "title": title,
                "order": -1000,
                "status": status,
                "tasks": tasks,
                "createdAt": now + timedelta(days=day),
            }
            for unit, title, status, day in [
                (second, "Second", "published", 2),
                (first, "First", "published", 1),
                (draft, "Draft", "draft", 0),
            ]
        ]
    )
    await db["student_unit_progress"].insert_one(
        {
            "studentUserId": str(finished),
            "unitId": str(first),
            "status": "completed",
            "completedTaskRefs": [tasks[1]],
            "attemptsCount": 2,
            "latestTimeSpentSeconds": 500,
            "latestBand": 8,
            "attempts": [
                {"attemptNumber": 2, "band": 8, "submittedAt": now},
                {"attemptNumber": 1, "band": 6.5},
            ],
        }
    )
    await db["student_task_attempts"].insert_many(
        [
            {
                "studentUserId": str(finished),
                "unitId": str(first),
                "status": "completed",
                **tasks[0],
                "submittedAt": now,
                "score": {"band": 8},
                "totalTimeSpentSeconds": 100,
            },
            {
                "studentUserId": str(finished),
                "unitId": str(first),
                "status": "completed",
                **tasks[0],
                "submittedAt": now - timedelta(hours=1),
                "score": {"band": 6},
                "totalTimeSpentSeconds": 400,
                "submitReason": "page-hide",
                "payload": {"events": [{"tabSwitchCount": 1}]},
            },
            {
                "studentUserId": str(finished),
                "unitId": str(first),
                "status": "completed",
                **tasks[1],
                "sourceRefs": {"writingTask1AnalysisId": str(owned_analysis)},
            },
            {
                "studentUserId": str(inactive),
                "unitId": str(second),
                "status": "completed",
                **tasks[1],
                "totalTimeSpentSeconds": 400,
                "sourceRefs": {"writingTask1AnalysisId": str(foreign_analysis)},
            },
        ]
    )
    await db["writing_task1_analyses"].insert_many(
        [
            {
                "_id": owned_analysis,
                "studentEmail": f"{finished}@example.com",
                "diagnosis": {"taskIssues": ["Possibly off-topic"]},
            },
            {
                "_id": foreign_analysis,
                "studentUserId": str(foreign),
                "summary": "Possible plagiarism",
            },
        ]
    )
    path = f"/api/v1/teacher/classes/{class_id}"
    try:
        overview = await async_client.get(f"{path}/homework-units", headers=headers)
        assert overview.status_code == 200
        data = overview.json()
        assert data["class"] == {"_id": str(class_id), "teacherId": teacher, "name": "IELTS"}
        assert data["classId"] == str(class_id)
        assert data["selectedUnitId"] == str(first)
        assert [unit["unitId"] for unit in data["units"][:2]] == [str(first), str(second)]
        assert data["units"][0] == {
            "_id": str(first),
            "unitId": str(first),
            "title": "First",
            "order": -1000,
            "status": "published",
            "tasks": tasks,
            "statusSummary": {"completedStudents": 1, "totalStudents": 2},
        }
        assert str(draft) not in {unit["unitId"] for unit in data["units"]}
        rows = {row["studentId"]: row for row in data["rows"]}
        assert set(rows) == {str(finished), str(inactive)}
        assert rows[str(inactive)]["missingTasks"] == ["Task", "Task"]
        done = rows[str(finished)]
        assert done["completedTasks"] == done["totalTasks"] == 2
        assert done["status"] == "complete"
        assert done["sectionScores"] == {
            "reading": 6,
            "listening": None,
            "writingTask1": None,
            "writingTask2": None,
        }
        assert done["overallScore"] == 6.5
        assert done["attemptsCount"] == 2
        assert done["timeSpentSeconds"] == 500
        assert done["attemptScores"] == [
            {"attemptNumber": 1, "score": 6.5, "submittedAt": None},
            {"attemptNumber": 2, "score": 8, "submittedAt": "2026-11-30T08:00:00.000Z"},
        ]
        assert done["risk"] == {
            "level": "high",
            "reasons": [
                "1 auto-submitted attempt(s) detected.",
                "Browser/tab switch activity detected.",
                "High score submitted in unusually short time.",
                "Missing or zero timing data in one or more attempts.",
                "Writing analysis flagged possible off-topic/AI/plagiarism concerns.",
            ],
        }

        detail = await async_client.get(f"{path}/units/{second}/homework", headers=headers)
        assert detail.status_code == 200
        data = detail.json()
        assert data["selectedUnitId"] == str(second)
        assert set(data["units"][0]) == {"unitId", "title", "order", "statusSummary"}
        rows = {row["studentId"]: row for row in data["rows"]}
        assert rows[str(inactive)]["completedTasks"] == 1
        assert rows[str(inactive)]["timeSpentSeconds"] == 400
        assert rows[str(inactive)]["risk"] == {"level": "clean", "reasons": []}
        unavailable = await async_client.get(f"{path}/units/{draft}/homework", headers=headers)
        assert unavailable.json()["selectedUnitId"] == str(first)
        for denied_headers in (
            auth(f"other-{teacher}", "teacher", str(tenant)),
            auth(teacher, "teacher", str(ObjectId())),
        ):
            denied = await async_client.get(f"{path}/homework-units", headers=denied_headers)
            assert denied.status_code == 404
            assert denied.json() == {"message": "Class not found."}
    finally:
        await db["daily_task_units"].delete_many({"_id": {"$in": [first, second, draft]}})


async def test_classroom_attempt_history_serves_completed_legacy_records_with_native_fallback(
    async_client: AsyncClient,
):
    db = db_manager.get_database()
    tenant, class_id, legacy_student, native_student, removed, wrong_teacher = (
        ObjectId() for _ in range(6)
    )
    teacher = f"teacher-{uuid4().hex}"
    headers = auth(teacher, "teacher", str(tenant))
    now = datetime(2026, 11, 30, 8, 0, 0, 125000, tzinfo=UTC)
    await db["classes"].insert_one(
        {"_id": class_id, "teacherId": teacher, "organizationId": tenant}
    )
    await db["class_memberships"].insert_many(
        [
            {
                "classId": class_id,
                "teacherId": teacher,
                "studentId": str(legacy_student),
                "status": "active",
            },
            {"classId": str(class_id), "studentId": native_student, "status": "active"},
            {
                "classId": class_id,
                "teacherId": teacher,
                "studentId": str(removed),
                "status": "removed",
            },
            {
                "classId": class_id,
                "teacherId": "other-teacher",
                "studentId": str(wrong_teacher),
                "status": "active",
            },
        ]
    )
    task_id, analysis_id = ObjectId(), ObjectId()
    await db["student_task_attempts"].insert_many(
        [
            *(
                {
                    "studentUserId": str(legacy_student),
                    "status": "completed",
                    "taskRefId": f"task-{index}",
                    "submittedAt": now - timedelta(seconds=index),
                    "createdAt": now - timedelta(seconds=index),
                }
                for index in range(1, 123)
            ),
            {
                "_id": task_id,
                "studentUserId": legacy_student,
                "status": "completed",
                "taskType": "writing_task1",
                "taskRefId": "newest",
                "submittedAt": now - timedelta(seconds=1),
                "createdAt": now,
                "updatedAt": now,
                "score": {"band": 6.5},
                "unitTaskOrder": None,
                "__v": 2,
                "payload": {
                    "submission": {"text": "Student essay", "id": analysis_id, "savedAt": now}
                },
                "sourceRefs": {"writingTask1AnalysisId": str(analysis_id)},
                "internalMetadata": "excluded",
            },
            {"studentUserId": str(legacy_student), "status": "in_progress", "submittedAt": now},
            {"studentUserId": str(removed), "status": "completed", "taskRefId": "private"},
        ]
    )
    native_id, mixed_id = f"native-{uuid4().hex}", f"mixed-{uuid4().hex}"
    await db["examination_attempts"].insert_many(
        [
            {
                "_id": attempt_id,
                "studentId": str(student_id),
                "testId": "test-reading",
                "section": "reading",
                "status": "completed",
                "startedAt": now,
                "createdAt": now,
            }
            for attempt_id, student_id in ((native_id, native_student), (mixed_id, legacy_student))
        ]
    )
    path = f"/api/v1/teacher/classes/{class_id}/students"
    response = await async_client.get(f"{path}/{legacy_student}/attempts", headers=headers)
    assert response.status_code == 200
    history = response.json()
    assert history["studentId"] == str(legacy_student)
    assert history["count"] == len(history["attempts"]) == 120
    assert [attempt["taskRefId"] for attempt in history["attempts"]] == [
        "newest",
        *(f"task-{index}" for index in range(1, 120)),
    ]
    assert history["attempts"][0] == {
        "_id": str(task_id),
        "studentUserId": str(legacy_student),
        "status": "completed",
        "taskType": "writing_task1",
        "taskRefId": "newest",
        "submittedAt": "2026-11-30T07:59:59.125Z",
        "createdAt": "2026-11-30T08:00:00.125Z",
        "updatedAt": "2026-11-30T08:00:00.125Z",
        "score": {"band": 6.5},
        "unitTaskOrder": None,
        "__v": 2,
        "payload": {
            "submission": {
                "text": "Student essay",
                "id": str(analysis_id),
                "savedAt": "2026-11-30T08:00:00.125Z",
            }
        },
        "sourceRefs": {"writingTask1AnalysisId": str(analysis_id)},
    }
    native = await async_client.get(f"{path}/{native_student}/attempts", headers=headers)
    assert native.status_code == 200
    assert [attempt["id"] for attempt in native.json()["attempts"]] == [native_id]
    modern = await async_client.get(
        f"/api/v1/examinations/teacher/classes/{class_id}/students/{legacy_student}/attempts",
        headers=headers,
    )
    assert modern.status_code == 200
    assert [attempt["id"] for attempt in modern.json()] == [mixed_id]
    for denied_student, denied_headers in (
        (removed, headers),
        (wrong_teacher, headers),
        (legacy_student, auth(teacher, "teacher", str(ObjectId()))),
        (native_student, auth(f"other-{teacher}", "teacher", str(tenant))),
    ):
        denied = await async_client.get(f"{path}/{denied_student}/attempts", headers=denied_headers)
        assert denied.status_code == 403
        assert denied.json() == {"message": "Student is not an active member of this class."}
    assert (await async_client.get(f"{path}/{legacy_student}/attempts")).status_code == 401
    assert (
        await async_client.get(
            f"{path}/{legacy_student}/attempts", headers=auth(f"student-{uuid4().hex}", "student")
        )
    ).status_code == 403


async def test_teacher_student_analytics_reads_only_an_authorized_students_snapshot(
    async_client: AsyncClient,
):
    db = db_manager.get_database()
    class_id, tenant, foreign_tenant, student, no_snapshot, removed, foreign, missing = (
        ObjectId() for _ in range(8)
    )
    teacher = f"teacher-{uuid4().hex}"
    email = f"{student}@example.com"
    snapshot_id = ObjectId()
    await db["classes"].insert_one(
        {"_id": class_id, "teacherId": teacher, "organizationId": tenant}
    )
    await db["users"].insert_many(
        [
            {
                "_id": student,
                "role": "student",
                "email": f"  {email.upper()}  ",
                "organizationId": tenant,
            },
            {"_id": no_snapshot, "role": "student", "email": f"{no_snapshot}@example.com"},
            {"_id": removed, "role": "student", "email": f"{removed}@example.com"},
            {
                "_id": foreign,
                "role": "student",
                "email": f"{foreign}@example.com",
                "organization_id": foreign_tenant,
            },
        ]
    )
    await db["class_memberships"].insert_many(
        [
            {"classId": class_id, "teacherId": teacher, "studentId": str(user), "status": status}
            for user, status in (
                (student, "active"),
                (no_snapshot, "active"),
                (removed, "removed"),
                (foreign, "active"),
                (missing, "active"),
            )
        ]
    )
    now = datetime(2026, 11, 30, 7, 0, 0, 123000, tzinfo=UTC)
    ranges = {"week": {"bandChart": [{"label": "Monday", "band": 6.5}]}}
    heatmap = {"months": ["Nov"], "activityData": [24]}
    activity = {"entries": [{"dateKey": "2026-11-30", "visited": True, "taskActiveMinutes": 24}]}
    await db["studentanalytics"].insert_many(
        [
            {
                "_id": snapshot_id,
                "studentId": email,
                "ranges": ranges,
                "heatmap": heatmap,
                "studyActivity": activity,
                "createdAt": now,
                "updatedAt": now,
                "__v": 3,
                "internalMetadata": "excluded",
            },
            {"studentId": f"{foreign}@example.com", "ranges": ranges},
            {"studentId": f"{removed}@example.com", "ranges": ranges},
        ]
    )
    path = f"/api/v1/teacher/classes/{class_id}/students"
    headers = auth(teacher, "teacher", str(tenant))
    response = await async_client.get(f"{path}/{student}/analytics", headers=headers)
    assert response.status_code == 200
    assert response.json() == {
        "studentId": str(student),
        "analytics": {
            "_id": str(snapshot_id),
            "studentId": email,
            "ranges": ranges,
            "heatmap": heatmap,
            "studyActivity": activity,
            "createdAt": "2026-11-30T07:00:00.123Z",
            "updatedAt": "2026-11-30T07:00:00.123Z",
            "__v": 3,
        },
    }
    empty = await async_client.get(f"{path}/{no_snapshot}/analytics", headers=headers)
    assert empty.status_code == 200
    assert empty.json() == {"studentId": str(no_snapshot), "analytics": None}
    assert (
        await db["studentanalytics"].find_one({"studentId": f"{no_snapshot}@example.com"}) is None
    )
    gone = await async_client.get(f"{path}/{missing}/analytics", headers=headers)
    assert gone.status_code == 404
    assert gone.json() == {"message": "Student not found."}
    for denied_student, denied_headers in (
        (removed, headers),
        (foreign, headers),
        (student, auth(teacher, "teacher", str(foreign_tenant))),
        (student, auth(f"other-{teacher}", "teacher", str(tenant))),
    ):
        denied = await async_client.get(
            f"{path}/{denied_student}/analytics", headers=denied_headers
        )
        assert denied.status_code == 403
        assert denied.json() == {"message": "Student is not an active member of this class."}
    assert (await async_client.get(f"{path}/{student}/analytics")).status_code == 401
    assert (
        await async_client.get(
            f"{path}/{student}/analytics", headers=auth(f"student-{uuid4().hex}", "student")
        )
    ).status_code == 403


async def test_student_and_teacher_notification_inboxes_are_private(async_client: AsyncClient):
    suffix = uuid4().hex
    teacher_id, student_id = f"teacher-{suffix}", f"student-{suffix}"
    teacher_note, student_note = ObjectId(), ObjectId()
    now = datetime(2026, 2, 3, tzinfo=UTC)
    db = db_manager.get_database()
    await db["notifications"].insert_many(
        [
            {"_id": teacher_note, "recipientId": teacher_id, "type": "info", "createdAt": now},
            {
                "_id": student_note,
                "recipientId": student_id,
                "type": "class_message",
                "title": "Homework",
                "message": "Read chapter one",
                "data": {"classId": teacher_note},
                "read": False,
                "createdAt": now,
            },
            *(
                {"recipientId": student_id, "createdAt": now - timedelta(days=i)}
                for i in range(1, 41)
            ),
        ]
    )
    student_path = "/api/v1/student/notifications"
    teacher_path = "/api/v1/teacher/notifications"
    student = auth(student_id, "student")
    teacher = auth(teacher_id, "teacher")
    inbox = (await async_client.get(student_path, headers=student)).json()["notifications"]
    assert len(inbox) == 40
    assert inbox[0]["_id"] == str(student_note)
    assert inbox[0]["data"] == {"classId": str(teacher_note)}
    assert inbox[0]["createdAt"] == "2026-02-03T00:00:00.000Z"
    teacher_inbox = (await async_client.get(teacher_path, headers=teacher)).json()["notifications"]
    assert [item["_id"] for item in teacher_inbox] == [str(teacher_note)]
    assert (await async_client.get(teacher_path, headers=student)).status_code == 403
    assert (await async_client.get(student_path)).status_code == 401

    foreign = await async_client.patch(f"{teacher_path}/{student_note}/read", headers=teacher)
    assert foreign.status_code == 404
    assert (
        await async_client.patch(f"{student_path}/invalid/read", headers=student)
    ).status_code == 400
    for path, note_id, headers in (
        (student_path, student_note, student),
        (teacher_path, teacher_note, teacher),
    ):
        for _ in range(2):
            response = await async_client.patch(f"{path}/{note_id}/read", headers=headers)
            assert response.status_code == 200
            assert response.json() == {"message": "Notification marked as read."}
        assert (await db["notifications"].find_one({"_id": note_id}))["read"] is True
