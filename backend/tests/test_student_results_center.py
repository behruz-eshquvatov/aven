from datetime import UTC, datetime
from uuid import uuid4

from bson import ObjectId
from httpx import AsyncClient

from app.core.security import create_access_token
from app.infrastructure.database import db_manager

PATH = "/api/v1/students/me/results"


async def test_results_center_preserves_groups_filters_and_attempt_navigation(
    async_client: AsyncClient,
):
    suffix = uuid4().hex
    student_id = f"center-{suffix}"
    reading_id = f"reading-{suffix}"
    listening_id = f"listening-{suffix}"
    writing_id = ObjectId()
    same_date = datetime(2026, 1, 3, tzinfo=UTC)
    reading = {
        "studentUserId": student_id,
        "status": "completed",
        "taskType": "reading",
        "taskRefId": reading_id,
        "sourceType": "reading_full",
        "attemptNumber": 8,
        "submittedAt": same_date,
        "score": {"band": 7, "correctCount": 32, "totalQuestions": 40},
        "payload": {
            "private": "outside contract",
            "evaluation": {
                "band": "7",
                "answerItems": [{"questionNumber": 1, "isCorrect": True}],
                "incorrectItems": [{"questionNumber": 2, "isCorrect": False, "private": "hidden"}],
            },
            "blockResults": [{"blockId": "block-1", "answerItems": [{"isCorrect": True}]}],
        },
    }
    db = db_manager.get_database()
    await db["reading_tests"].insert_one(
        {"_id": reading_id, "book": 18, "test": 2, "module": "academic"}
    )
    await db["listening_tests"].insert_one({"_id": listening_id, "title": "Listening 1"})
    await db["writing_task2_items"].insert_one(
        {"_id": writing_id, "questionTopic": "Public transport", "essayType": "Opinion Essay"}
    )
    await db["student_task_attempts"].insert_many(
        [
            {**reading, "_id": f"{suffix}-a", "attemptCategory": "daily"},
            {
                **reading,
                "_id": f"{suffix}-b",
                "attemptCategory": "additional",
                "sourceType": "daily_unit",
            },
            {
                **reading,
                "taskType": "listening",
                "taskRefId": f"{listening_id}::part:2",
                "sourceType": "listening_part",
                "submittedAt": datetime(2026, 1, 4, tzinfo=UTC),
            },
            {
                **reading,
                "taskType": "writing_task2",
                "taskRefId": str(writing_id),
                "sourceRefs": {"writingTask2AnalysisId": "analysis/2"},
                "payload": {
                    "submission": {"wordsCount": 280},
                    "analysis": {"status": "COMPLETED", "diagnosis": {"weakAreas": []}},
                },
                "submittedAt": datetime(2026, 1, 5, tzinfo=UTC),
            },
            {**reading, "studentUserId": f"{student_id}-other"},
            {**reading, "status": "in_progress"},
        ]
    )
    token = create_access_token(student_id, "results@test.com", "student")
    headers = {"Authorization": f"Bearer {token}"}
    response = await async_client.get(PATH, headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["activeFilter"] == "all"
    assert data["count"] == 3
    counts = {item["key"]: item["count"] for item in data["filters"]}
    assert counts["all"] == 3
    assert (
        counts["part_by_part"]
        == counts["question_type_task"]
        == counts["listening_question_task"]
        == 1
    )
    writing, listening, reading_group = data["groups"]
    assert writing["readableTitle"] == "Writing Task 2 - Public transport"
    assert writing["taskMeta"] == {
        "questionTopic": "Public transport",
        "essayType": "opinion_essay",
    }
    assert writing["latestAttempt"]["payloadSummary"]["wordsCount"] == 280
    assert writing["latestAttempt"]["payloadSummary"]["analysisStatus"] == "completed"
    assert writing["navigation"]["route"].endswith(f"?set={writing_id}&analysisId=analysis%2F2")
    assert listening["taskMeta"]["partNumber"] == 2
    assert listening["readableTitle"] == "Listening Question Task - Part 2 - Listening 1"
    assert reading_group["readableTitle"] == "Reading Full Test - Cambridge 18 Test 2"
    assert reading_group["taskMeta"] == {
        "testTitle": "",
        "module": "academic",
        "book": 18,
        "test": 2,
    }
    assert reading_group["attemptCategoryBreakdown"] == {"daily": 1, "additional": 1}
    assert reading_group["taskGroupId"] == f"reading_full_test::reading_full::{reading_id}"
    attempts = reading_group["attempts"]
    assert [a["attemptId"] for a in attempts] == [f"{suffix}-b", f"{suffix}-a"]
    assert [a["groupAttemptNumber"] for a in attempts] == [2, 1]
    assert [a["attemptNumber"] for a in attempts] == [8, 8]
    assert reading_group["navigation"]["route"] == (
        f"/student/results/reading/full/{reading_id}/attempt-2?sourceType=reading_full"
        f"&taskGroupId=reading_full_test%3A%3Areading_full%3A%3A{reading_id}"
    )
    review = attempts[0]["payloadSummary"]
    assert review["evaluation"]["answerItems"][0]["isCorrect"] is True
    assert review["blockResults"][0]["answerItems"][0]["isCorrect"] is True
    assert "private" not in review["evaluation"]["incorrectItems"][0]
    assert "payload" not in attempts[0]

    filtered = await async_client.get(
        PATH, headers=headers, params={"category": " Listening_Part "}
    )
    assert filtered.status_code == 200
    assert filtered.json()["activeFilter"] == "part_by_part"
    assert filtered.json()["groups"] == [listening]
    assert filtered.json()["filters"] == data["filters"]


async def test_results_center_empty_filter_alias_and_role_guards(async_client: AsyncClient):
    student = create_access_token(f"center-{uuid4()}", "empty@test.com", "student")
    headers = {"Authorization": f"Bearer {student}"}
    response = await async_client.get(PATH, headers=headers, params={"category": "reading_full"})
    assert response.status_code == 200
    data = response.json()
    assert data["activeFilter"] == "reading_full_test"
    assert data["groups"] == []
    assert data["count"] == 0
    assert all(item["count"] == 0 for item in data["filters"])
    assert (await async_client.get(PATH)).status_code == 401
    teacher = create_access_token(f"teacher-{uuid4()}", "teacher@test.com", "teacher")
    assert (
        await async_client.get(PATH, headers={"Authorization": f"Bearer {teacher}"})
    ).status_code == 403
