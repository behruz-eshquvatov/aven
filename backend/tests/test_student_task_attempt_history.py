from datetime import UTC, datetime, timedelta
from uuid import uuid4

from bson import ObjectId
from httpx import AsyncClient

from app.core.security import create_access_token
from app.infrastructure.database import db_manager

PATH = "/api/v1/students/me/task-attempts"
RECENT_PATH = "/api/v1/students/me/daily-tasks/recent-completed"


async def test_legacy_task_attempt_history_filters_paginates_and_scopes_to_student(
    async_client: AsyncClient,
):
    student_id = f"task-history-{uuid4()}"
    headers = {
        "Authorization": f"Bearer {create_access_token(student_id, 'student@test.com', 'student')}"
    }
    submitted_at = datetime(2026, 1, 2, tzinfo=UTC)
    record = {
        "studentUserId": student_id,
        "attemptCategory": "daily",
        "taskType": "listening",
        "taskRefId": "lesson-1",
        "sourceType": "daily_unit",
        "submittedAt": submitted_at,
        "totalTimeSpentSeconds": 3660.5,
        "score": {"band": 7.5, "percentage": None, "correctCount": 30},
        "payload": {"internal": True},
    }
    first_id, second_id = ObjectId(), ObjectId()
    collection = db_manager.get_database()["student_task_attempts"]
    await collection.insert_many(
        [
            {**record, "_id": first_id},
            {**record, "_id": second_id, "submittedAt": submitted_at - timedelta(days=1)},
            {**record, "attemptCategory": "additional", "taskType": "reading"},
            {**record, "taskRefId": "lesson-2"},
            {**record, "sourceType": "listening_full"},
            {**record, "studentUserId": f"{student_id}-other"},
        ]
    )

    response = await async_client.get(
        PATH,
        headers=headers,
        params={
            "attemptCategory": " DAILY ",
            "taskType": "Listening",
            "taskRefId": " lesson-1 ",
            "sourceType": "Daily Unit",
            "limit": "1",
            "page": "999",
        },
    )
    assert response.status_code == 200
    result = response.json()
    assert result["count"] == 1
    assert result["total"] == 2
    assert result["pagination"] == {"page": 2, "limit": 1, "totalPages": 2}
    attempt = result["attempts"][0]
    assert attempt["id"] == str(second_id)
    assert attempt["submittedAt"] == "2026-01-01T00:00:00.000Z"
    assert attempt["totalTimeSpentSeconds"] == 3661
    assert attempt["totalTimeSpentLabel"] == "1h 1m"
    assert attempt["score"] == {
        "band": 7.5,
        "percentage": 0,
        "correctCount": 30,
        "incorrectCount": None,
        "totalQuestions": None,
    }
    assert "payload" not in attempt
    assert "studentUserId" not in attempt

    result = (
        await async_client.get(PATH, headers=headers, params={"limit": "200", "page": "invalid"})
    ).json()
    assert result["total"] == 5
    assert result["pagination"] == {"page": 1, "limit": 100, "totalPages": 1}


async def test_legacy_task_attempt_history_empty_result_and_role_guards(async_client: AsyncClient):
    student_id = f"task-history-{uuid4()}"
    student_token = create_access_token(student_id, "empty@test.com", "student")
    teacher_token = create_access_token(f"teacher-{uuid4()}", "teacher@test.com", "teacher")
    response = await async_client.get(
        PATH, headers={"Authorization": f"Bearer {student_token}"}, params={"limit": "-10"}
    )
    assert response.status_code == 200
    assert response.json() == {
        "count": 0,
        "total": 0,
        "pagination": {"page": 1, "limit": 20, "totalPages": 1},
        "attempts": [],
    }
    assert (await async_client.get(PATH)).status_code == 401
    response = await async_client.get(PATH, headers={"Authorization": f"Bearer {teacher_token}"})
    assert response.status_code == 403


async def test_legacy_recent_completions_preserve_result_links_and_filter_before_limiting(
    async_client: AsyncClient,
):
    student_id = f"task-history-{uuid4()}"
    token = create_access_token(student_id, "recent@test.com", "student")
    headers = {"Authorization": f"Bearer {token}"}
    writing = {
        "studentUserId": student_id,
        "status": "completed",
        "attemptCategory": "daily",
        "taskType": "writing_task2",
        "taskRefId": "essay/one",
        "unitTitle": "Unit 1",
        "taskLabel": "Opinion essay",
        "submittedAt": datetime(2026, 1, 3, tzinfo=UTC),
        "payload": {"submission": {"analysisId": "analysis?1"}, "private": True},
    }
    listening = {
        "studentUserId": student_id,
        "status": "completed",
        "attemptCategory": "daily",
        "taskType": "listening",
        "taskRefId": "test 1::part:2",
        "sourceType": "listening_part",
        "attemptNumber": 2,
        "submittedAt": datetime(2026, 1, 2, tzinfo=UTC),
        "score": {"band": 7.5, "correctCount": 8, "totalQuestions": 10},
    }
    reading = {
        **listening,
        "taskType": "reading",
        "taskRefId": "passage/3",
        "sourceType": "reading_passage",
        "submittedAt": datetime(2026, 1, 1, tzinfo=UTC),
    }
    collection = db_manager.get_database()["student_task_attempts"]
    await collection.insert_many(
        [
            writing,
            listening,
            reading,
            {**writing, "studentUserId": f"{student_id}-other"},
            {**writing, "status": "in_progress", "submittedAt": datetime(2026, 1, 5, tzinfo=UTC)},
            {
                **writing,
                "attemptCategory": "additional",
                "submittedAt": datetime(2026, 1, 4, tzinfo=UTC),
            },
        ]
    )
    response = await async_client.get(
        RECENT_PATH, headers=headers, params={"attemptCategory": " DAILY ", "limit": "3"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["count"] == 3
    alias = await async_client.get(
        f"{PATH}/recent-completed",
        headers=headers,
        params={"attemptCategory": " DAILY ", "limit": "3"},
    )
    assert alias.status_code == 200
    assert alias.json() == data
    essay, audio, passage = data["items"]
    assert essay["title"] == "Unit 1: Opinion essay"
    assert (
        essay["to"] == "/student/tests/writingTask2/result?set=essay%2Fone&analysisId=analysis%3F1"
    )
    assert "payload" not in essay
    assert audio["detail"] == "8/10 - band 7.5"
    assert audio["to"] == (
        "/student/results/listening/question/test%201%3A%3Apart%3A2/attempt-2"
        "?sourceType=listening_part"
    )
    assert passage["to"] == (
        "/student/results/reading/question/passage%2F3/attempt-2?sourceType=reading_passage"
    )


async def test_legacy_recent_completions_limit_and_role_guards(async_client: AsyncClient):
    student_id = f"task-history-{uuid4()}"
    student_token = create_access_token(student_id, "empty@test.com", "student")
    teacher_token = create_access_token(f"teacher-{uuid4()}", "teacher@test.com", "teacher")
    headers = {"Authorization": f"Bearer {student_token}"}
    response = await async_client.get(RECENT_PATH, headers=headers)
    assert response.json() == {"count": 0, "items": []}
    collection = db_manager.get_database()["student_task_attempts"]
    await collection.insert_many(
        [{"studentUserId": student_id, "status": "completed"} for _ in range(41)]
    )
    response = await async_client.get(RECENT_PATH, headers=headers, params={"limit": "-5"})
    assert response.json()["count"] == 11
    response = await async_client.get(RECENT_PATH, headers=headers, params={"limit": "100"})
    assert response.json()["count"] == 40
    assert (await async_client.get(RECENT_PATH)).status_code == 401
    response = await async_client.get(
        RECENT_PATH, headers={"Authorization": f"Bearer {teacher_token}"}
    )
    assert response.status_code == 403
