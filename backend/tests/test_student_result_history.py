from datetime import UTC, datetime, timedelta
from uuid import uuid4

from bson import ObjectId
from httpx import AsyncClient

from app.core.security import create_access_token
from app.infrastructure.database import db_manager

PATH = "/api/v1/students/me/results/history"


async def test_history_groups_legacy_attempts_and_preserves_catalog_titles(
    async_client: AsyncClient,
):
    suffix = uuid4().hex
    student_id = f"history-{suffix}"
    reading_id = f"reading-{suffix}"
    listening_id = f"listening-{suffix}"
    writing_id = ObjectId()
    start = datetime(2026, 1, 1, tzinfo=UTC)
    token = create_access_token(student_id, "history@test.com", "student")
    headers = {"Authorization": f"Bearer {token}"}
    db = db_manager.get_database()
    await db["reading_tests"].insert_one({"_id": reading_id, "title": "Cambridge Reading"})
    await db["listening_tests"].insert_one({"_id": listening_id, "title": "Cambridge Listening"})
    await db["writing_task1_items"].insert_one(
        {"_id": writing_id, "questionTopic": "A railway map"}
    )
    base = {
        "studentUserId": student_id,
        "status": "completed",
        "taskType": "reading",
        "taskRefId": reading_id,
        "taskLabel": "Older title",
    }
    await db["student_task_attempts"].insert_many(
        [
            {
                **base,
                "sourceType": "reading_full" if number % 2 else "daily_unit",
                "attemptNumber": number,
                "submittedAt": start + timedelta(days=number),
                "score": {"band": 7.5, "percentage": 80, "correctCount": 32, "totalQuestions": 40},
            }
            for number in range(1, 8)
        ]
        + [
            {
                **base,
                "taskType": "listening",
                "taskRefId": f"{listening_id}::part:3",
                "sourceType": "listening_part",
                "submittedAt": start,
            },
            {
                **base,
                "taskType": "writing_task1",
                "taskRefId": str(writing_id),
                "sourceRefs": {"writingTask1AnalysisId": "report/1"},
                "createdAt": start + timedelta(days=10),
            },
            {**base, "studentUserId": f"{student_id}-other", "submittedAt": start},
            {**base, "status": "in_progress", "submittedAt": start},
            {**base, "taskRefId": ""},
        ]
    )

    response = await async_client.get(PATH, headers=headers, params={"category": "Unknown"})
    assert response.status_code == 200
    data = response.json()
    assert data["activeCategory"] == "all"
    assert data["count"] == 3
    assert [f["key"] for f in data["filters"]] == [
        "all",
        "writing_task1",
        "writing_task2",
        "reading_full",
        "listening_full",
        "reading_question",
        "listening_question",
    ]
    counts = {f["key"]: f["count"] for f in data["filters"]}
    assert counts["all"] == 3
    assert counts["writing_task1"] == counts["reading_full"] == counts["listening_question"] == 1
    writing, reading, listening = data["groups"]
    assert writing["title"] == "Writing Task 1 - A railway map"
    assert writing["attemptsPreview"][0]["analysisId"] == "report/1"
    assert writing["openLatestTo"].endswith(f"?set={writing_id}&analysisId=report%2F1")
    assert listening["title"] == "Listening Question Task - Part 3 - Cambridge Listening"
    assert listening["categoryLabel"] == "ALL"
    assert reading["title"] == "Reading Full Test - Cambridge Reading"
    assert reading["attemptsCount"] == 7
    assert reading["latestScoreLabel"] == "32/40 - band 7.5"
    assert reading["latestPercentage"] == 80
    assert reading["latestAttemptNumber"] == 7
    assert len(reading["attemptsPreview"]) == 5
    assert [item["attemptNumber"] for item in reading["attemptsPreview"]] == [7, 6, 5, 4, 3]
    assert [item["isLatest"] for item in reading["attemptsPreview"]] == [
        True,
        False,
        False,
        False,
        False,
    ]
    filtered = (
        await async_client.get(PATH, headers=headers, params={"category": " READING_FULL "})
    ).json()
    assert filtered["count"] == 1
    assert filtered["groups"] == [reading]
    assert filtered["filters"] == data["filters"]


async def test_history_empty_results_and_student_role_guard(async_client: AsyncClient):
    student_token = create_access_token(f"history-{uuid4()}", "student@test.com", "student")
    headers = {"Authorization": f"Bearer {student_token}"}
    response = await async_client.get(PATH, params={"category": "writing_task2"}, headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["activeCategory"] == "writing_task2"
    assert data["groups"] == []
    assert data["count"] == 0
    assert all(item["count"] == 0 for item in data["filters"])
    assert (await async_client.get(PATH)).status_code == 401
    token = create_access_token(f"history-{uuid4()}", "teacher@test.com", "teacher")
    assert (
        await async_client.get(PATH, headers={"Authorization": f"Bearer {token}"})
    ).status_code == 403
