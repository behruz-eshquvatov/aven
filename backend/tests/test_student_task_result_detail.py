from datetime import UTC, datetime, timedelta
from uuid import uuid4

from httpx import AsyncClient

from app.core.security import create_access_token
from app.infrastructure.database import db_manager

PATH = "/api/v1/students/me/results/task-detail"


async def test_task_detail_selects_attempt_and_preserves_the_legacy_review_payload(
    async_client: AsyncClient,
):
    suffix = uuid4().hex
    student_id = f"detail-{suffix}"
    task_ref = f"passage-{suffix}"
    student_token = create_access_token(student_id, "detail@test.com", "student")
    headers = {"Authorization": f"Bearer {student_token}"}
    since = datetime(2026, 1, 1, tzinfo=UTC)
    attempt = {
        "studentUserId": student_id,
        "status": "completed",
        "taskType": "reading",
        "taskRefId": task_ref,
        "sourceType": "reading_question_family",
        "attemptNumber": 1,
        "submittedAt": since,
        "score": {"band": 7, "correctCount": 2, "totalQuestions": 3},
        "payload": {
            "unrelatedPrivateField": "hidden",
            "navigation": {"to": "/student/tests/reading"},
            "submission": {
                "practiceKey": " Matching Headings ",
                "partNumber": "2",
                "evaluation": {
                    "totalQuestions": 3,
                    "correctCount": 2,
                    "incorrectItems": [
                        {
                            "section": " Reading ",
                            "blockId": "block-1",
                            "questionNumber": "3",
                            "studentAnswer": " A ",
                            "acceptedAnswers": [" ", " B ", "x" * 130]
                            + [str(i) for i in range(12)],
                            "private": True,
                        }
                    ],
                },
                "passageTiming": [
                    {"passageNumber": 0, "timeSpentSeconds": 10},
                    {"timeSpentSeconds": 44.5},
                ],
                "blockResults": [
                    {"blockId": ""},
                    {
                        "blockId": " block-1 ",
                        "questionFamily": "Matching Headings",
                        "percentage": 68,
                    },
                ],
            },
        },
    }
    db = db_manager.get_database()
    await db["reading_passages"].insert_one({"_id": task_ref, "passageTitle": "Forest Ecology"})
    await db["student_task_attempts"].insert_many(
        [
            attempt,
            {**attempt, "attemptNumber": 2, "submittedAt": since + timedelta(days=1)},
            {
                **attempt,
                "attemptNumber": 3,
                "sourceType": "reading_passage",
                "submittedAt": since + timedelta(days=2),
            },
            {**attempt, "attemptNumber": 4, "status": "in_progress"},
            {**attempt, "attemptNumber": 5, "studentUserId": f"{student_id}-other"},
        ]
    )
    params = {
        "taskType": " Reading ",
        "taskRefId": f" {task_ref} ",
        "sourceType": " Reading Question Family ",
    }
    response = await async_client.get(
        PATH, headers=headers, params={**params, "attemptNumber": "1"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["task"]["title"] == "Reading Question Task - Matching Headings - Forest Ecology"
    assert data["task"]["sourceType"] == "reading_question_family"
    assert data["task"]["latestAttemptNumber"] == 2
    assert data["task"]["attemptsCount"] == 2
    assert [item["attemptNumber"] for item in data["attempts"]] == [2, 1]
    assert data["activeAttemptNumber"] == 1
    active = data["activeAttempt"]
    assert active == data["attempts"][1]
    assert active["scoreLabel"] == "2/3 - band 7.0"
    assert active["to"].endswith("/attempt-1?sourceType=reading_question_family")
    assert "payload" not in active and "studentUserId" not in active
    review = active["payloadSummary"]
    assert review["route"] == "/student/tests/reading"
    assert review["partNumber"] == 2
    assert review["evaluation"]["incorrectCount"] == 1
    assert review["evaluation"]["percentage"] == 67
    incorrect = review["evaluation"]["incorrectItems"][0]
    assert incorrect["questionNumber"] == 3
    assert incorrect["studentAnswer"] == "A"
    assert incorrect["acceptedAnswers"][:2] == ["B", "x" * 120]
    assert len(incorrect["acceptedAnswers"]) == 8
    assert "private" not in incorrect
    assert review["passageTiming"] == [{"passageNumber": 2, "timeSpentSeconds": 45}]
    assert [block["blockId"] for block in review["blockResults"]] == ["block-1"]

    fallback = await async_client.get(
        PATH, headers=headers, params={**params, "attemptNumber": "99"}
    )
    assert fallback.json()["activeAttemptNumber"] == 2
    unfiltered = await async_client.get(
        PATH, headers=headers, params={"taskType": "reading", "taskRefId": task_ref}
    )
    assert unfiltered.json()["activeAttemptNumber"] == 3
    assert unfiltered.json()["task"]["attemptsCount"] == 3
    missing_source = await async_client.get(
        PATH, headers=headers, params={**params, "sourceType": "reading_full"}
    )
    assert missing_source.status_code == 404
    assert missing_source.json() == {
        "message": "No completed attempts were found for the selected task source."
    }


async def test_task_detail_requires_valid_task_and_owned_completed_attempts(
    async_client: AsyncClient,
):
    student_token = create_access_token(f"detail-{uuid4()}", "detail@test.com", "student")
    headers = {"Authorization": f"Bearer {student_token}"}
    missing = await async_client.get(PATH, headers=headers)
    assert missing.status_code == 400
    assert missing.json() == {"message": "`taskType` and `taskRefId` are required."}
    params = {"taskType": "listening", "taskRefId": str(uuid4())}
    await db_manager.get_database()["student_task_attempts"].insert_one(
        {**params, "studentUserId": f"detail-other-{uuid4()}", "status": "completed"}
    )
    no_attempts = await async_client.get(PATH, headers=headers, params=params)
    assert no_attempts.status_code == 404
    assert no_attempts.json() == {"message": "No completed attempts were found for this task."}
    assert (await async_client.get(PATH, params=params)).status_code == 401
    teacher = create_access_token(f"teacher-{uuid4()}", "teacher@test.com", "teacher")
    response = await async_client.get(
        PATH, params=params, headers={"Authorization": f"Bearer {teacher}"}
    )
    assert response.status_code == 403
