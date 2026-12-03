from datetime import UTC, datetime
from urllib.parse import quote
from uuid import uuid4

from httpx import AsyncClient

from app.core.security import create_access_token
from app.infrastructure.database import db_manager

PATH = "/api/v1/students/me/results"


async def test_result_group_attempts_preserve_order_through_encoded_links(
    async_client: AsyncClient,
):
    suffix = uuid4().hex
    student_id = f"center-{suffix}"
    task_ref = f"book/{suffix}::part:2"
    group_id = f"listening_question_task::listening_part::{task_ref}"
    url = f"{PATH}/{quote(group_id, safe='')}/attempts"
    double_encoded_url = f"{PATH}/{quote(quote(group_id, safe=''), safe='')}/attempts"
    token = create_access_token(student_id, "group@test.com", "student")
    headers = {"Authorization": f"Bearer {token}"}
    record = {
        "studentUserId": student_id,
        "taskType": "listening",
        "taskRefId": task_ref,
        "sourceType": "listening_part",
        "status": "completed",
        "attemptNumber": 7,
        "submittedAt": datetime(2026, 1, 2, tzinfo=UTC),
        "score": {"band": 0, "correctCount": 0, "totalQuestions": 6},
        "payload": {
            "submission": {"blockResults": [{"blockId": "first-block", "totalQuestions": 6}]}
        },
    }
    db = db_manager.get_database()
    await db["listening_tests"].insert_one(
        {
            "_id": f"book/{suffix}",
            "title": "Listening Practice",
            "parts": [{"partNumber": 2, "questionRange": {"start": 11, "end": 20}}],
        }
    )
    await db["student_task_attempts"].insert_many(
        [
            {**record, "_id": f"{suffix}-b", "attemptCategory": "additional"},
            {**record, "_id": f"{suffix}-a", "attemptCategory": "daily"},
            {**record, "sourceType": "listening_block"},
            {**record, "status": "in_progress"},
            {**record, "studentUserId": f"{student_id}-another"},
        ]
    )

    response = await async_client.get(url, headers=headers)
    assert response.status_code == 200
    result = response.json()
    assert result["taskGroupId"] == group_id
    assert result["sourceType"] == "listening_part"
    assert result["taskMeta"]["partNumber"] == 2
    assert result["readableTitle"] == "Listening Question Task - Part 2 - Listening Practice"
    assert result["attemptCount"] == 2
    assert result["attemptCategoryBreakdown"] == {"daily": 1, "additional": 1}
    assert [item["attemptId"] for item in result["attempts"]] == [f"{suffix}-b", f"{suffix}-a"]
    assert [item["groupAttemptNumber"] for item in result["attempts"]] == [2, 1]
    assert result["latestAttempt"] == result["attempts"][0]
    assert result["latestAttempt"]["score"]["totalQuestions"] == 10
    assert result["latestAttempt"]["payloadSummary"]["evaluation"]["incorrectCount"] == 10
    assert "latestScore" not in result
    assert (await async_client.get(double_encoded_url, headers=headers)).json() == result

    ascending = await async_client.get(url, headers=headers, params={"sort": " ASC "})
    assert ascending.status_code == 200
    assert ascending.json()["attempts"] == list(reversed(result["attempts"]))
    assert ascending.json()["latestAttempt"] == result["latestAttempt"]
    center = (await async_client.get(PATH, headers=headers)).json()
    center_group = next(group for group in center["groups"] if group["taskGroupId"] == group_id)
    assert center_group["attempts"] == result["attempts"]

    unknown_source = quote(f"listening_question_task::unknown::{task_ref}", safe="")
    missing = await async_client.get(f"{PATH}/{unknown_source}/attempts", headers=headers)
    assert missing.status_code == 404
    assert missing.json() == {
        "message": "No completed attempts were found for this specific task source."
    }
    outsider = create_access_token(f"center-{uuid4()}", "outside@test.com", "student")
    missing = await async_client.get(url, headers={"Authorization": f"Bearer {outsider}"})
    assert missing.status_code == 404
    assert missing.json() == {"message": "No completed attempts were found for this task group."}


async def test_result_group_attempts_require_valid_id_and_student_role(async_client: AsyncClient):
    url = f"{PATH}/not-a-task-group/attempts"
    student = create_access_token(f"center-{uuid4()}", "group@test.com", "student")
    invalid = await async_client.get(url, headers={"Authorization": f"Bearer {student}"})
    assert invalid.status_code == 400
    assert invalid.json() == {"message": "Invalid taskGroupId."}
    assert (await async_client.get(url)).status_code == 401
    teacher = create_access_token(f"teacher-{uuid4()}", "teacher@test.com", "teacher")
    assert (
        await async_client.get(url, headers={"Authorization": f"Bearer {teacher}"})
    ).status_code == 403
