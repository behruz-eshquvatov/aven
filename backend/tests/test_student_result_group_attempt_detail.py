from datetime import UTC, datetime, timedelta
from urllib.parse import quote
from uuid import uuid4

from bson import ObjectId
from httpx import AsyncClient

from app.core.security import create_access_token
from app.infrastructure.database import db_manager

PATH = "/api/v1/students/me/results"


def group_url(group: str, attempt: str) -> str:
    return f"{PATH}/{quote(group, safe='')}/attempts/{quote(attempt, safe='')}"


async def test_group_attempt_detail_preserves_refs_feedback_and_fallback(async_client: AsyncClient):
    suffix = uuid4().hex
    student_id = f"detail-{suffix}"
    task_id = f"book/{suffix}::part:2"
    older_id, newer_id = f"older-{suffix}", f"newer-{suffix}"
    group = f"listening_question_task::listening_part::{task_id}"
    date = datetime(2026, 1, 1, tzinfo=UTC)
    token = create_access_token(student_id, "group-detail@test.com", "student")
    headers = {"Authorization": f"Bearer {token}"}
    base = {
        "studentUserId": student_id,
        "taskType": "listening",
        "taskRefId": task_id,
        "sourceType": "listening_part",
        "status": "completed",
        "submittedAt": date,
        "attemptNumber": 12,
        "payload": {
            "evaluation": {
                "totalQuestions": 4,
                "correctCount": 1,
                "incorrectItems": [
                    {"questionFamily": "multiple_choice"},
                    {"blockType": "table_completion"},
                    {"questionFamily": "multiple choice"},
                ],
            },
            "passageTiming": [{"passageNumber": 1, "timeSpentSeconds": 199}],
            "blockResults": [{"blockId": "block-2", "totalQuestions": 4}],
        },
    }
    db = db_manager.get_database()
    await db["student_task_attempts"].insert_many(
        [
            {**base, "_id": older_id},
            {**base, "_id": newer_id, "attemptNumber": 13, "submittedAt": date + timedelta(days=1)},
        ]
    )

    for ref in ("Attempt-001", "12", older_id):
        response = await async_client.get(group_url(group, ref), headers=headers)
        assert response.status_code == 200
        result = response.json()
        assert result["activeAttemptRef"] == {
            "attemptId": older_id,
            "attemptNumber": 12,
            "groupAttemptNumber": 1,
        }
        assert result["latestAttempt"]["attemptId"] == newer_id
        assert result["activeAttempt"]["writingAnalysis"] is None
        assert "writingAnalysis" not in result["attempts"][1]
        detail = result["detailSummary"]
        assert detail["weakAreas"] == [
            {"label": "Multiple Choice", "incorrectCount": 2},
            {"label": "Table Completion", "incorrectCount": 1},
        ]
        assert detail["evaluation"]["percentage"] == 25
        assert detail["passageTiming"] == [{"passageNumber": 1, "timeSpentSeconds": 199}]
        assert detail["blockResults"][0]["blockId"] == "block-2"

    fallback = await async_client.get(group_url(group, "missing-ref"), headers=headers)
    assert fallback.json()["activeAttemptRef"]["attemptId"] == newer_id
    outsider = create_access_token(f"detail-{uuid4()}", "other@test.com", "student")
    denied = await async_client.get(
        group_url(group, older_id), headers={"Authorization": f"Bearer {outsider}"}
    )
    assert denied.status_code == 404


async def test_group_attempt_detail_only_enriches_owned_writing_analysis(async_client: AsyncClient):
    student_id = f"detail-{uuid4()}"
    student_email = f"{student_id}@test.com"
    token = create_access_token(student_id, student_email, "student")
    headers = {"Authorization": f"Bearer {token}"}
    task_id = f"essay-{uuid4()}"
    group = f"writing_task2::writing_task2::{task_id}"
    owned, legacy, foreign, unverified = [ObjectId() for _ in range(4)]
    db = db_manager.get_database()
    await db["writing_task2_analyses"].insert_many(
        [
            {
                "_id": owned,
                "studentUserId": student_id,
                "summary": "Owned report",
                "overallBand": 7,
            },
            {"_id": legacy, "studentEmail": student_email, "summary": "Legacy report"},
            {
                "_id": foreign,
                "studentUserId": "another-user",
                "studentEmail": student_email,
                "summary": "Foreign report",
            },
            {"_id": unverified, "summary": "No ownership metadata"},
        ]
    )
    await db["student_task_attempts"].insert_many(
        [
            {
                "studentUserId": student_id,
                "taskType": "writing_task2",
                "taskRefId": task_id,
                "status": "completed",
                "attemptNumber": 20 + index,
                "submittedAt": datetime(2026, 1, 1, tzinfo=UTC) + timedelta(days=index),
                "sourceRefs": {"writingTask2AnalysisId": str(analysis_id)},
            }
            for index, analysis_id in enumerate((owned, legacy, foreign, unverified))
        ]
    )
    for number, expected in enumerate(("Owned report", "Legacy report", None, None), start=1):
        response = await async_client.get(group_url(group, str(number)), headers=headers)
        assert response.status_code == 200
        analysis = response.json()["activeAttempt"]["writingAnalysis"]
        if expected is None:
            assert analysis is None
        else:
            assert analysis["summary"] == expected
            assert "studentEmail" not in analysis

    assert (await async_client.get(group_url(group, "1"))).status_code == 401
    teacher = create_access_token(f"teacher-{uuid4()}", "teacher@test.com", "teacher")
    response = await async_client.get(
        group_url(group, "1"), headers={"Authorization": f"Bearer {teacher}"}
    )
    assert response.status_code == 403
