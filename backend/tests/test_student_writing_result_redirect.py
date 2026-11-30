from datetime import UTC, datetime, timedelta
from urllib.parse import quote
from uuid import uuid4

from httpx import AsyncClient

from app.core.security import create_access_token
from app.infrastructure.database import db_manager

PATH = "/api/v1/students/me/results"


async def test_writing_redirect_follows_the_selected_attempt_from_the_results_center(
    async_client: AsyncClient,
):
    suffix = uuid4().hex
    student_id = f"redirect-{suffix}"
    email = f"{student_id}@test.com"
    task_ref = f"essay/{suffix}"
    task_group = f"writing_task2::writing_task2::{task_ref}"
    oldest_id = f"older-{suffix}"
    newest_id = f"newer-{suffix}"
    headers = {"Authorization": f"Bearer {create_access_token(student_id, email, 'student')}"}
    start = datetime(2026, 1, 1, tzinfo=UTC)
    record = {
        "studentUserId": student_id,
        "taskType": "writing_task2",
        "taskRefId": task_ref,
        "status": "completed",
        "attemptNumber": 10,
        "submittedAt": start,
    }
    await db_manager.get_database()["student_task_attempts"].insert_many(
        [
            {
                **record,
                "_id": oldest_id,
                "sourceRefs": {"writingTask2AnalysisId": "report/old?draft"},
            },
            {
                **record,
                "_id": newest_id,
                "attemptNumber": 11,
                "submittedAt": start + timedelta(days=1),
            },
            {
                **record,
                "taskType": "reading",
                "taskRefId": f"reading-{suffix}",
            },
            {
                **record,
                "taskType": "writing_task1",
                "taskRefId": f"chart-{suffix}",
                "sourceRefs": {"writingTask1AnalysisId": "chart-report"},
            },
        ]
    )

    center = await async_client.get(PATH, headers=headers, params={"category": "writing_task2"})
    assert center.status_code == 200
    group = center.json()["groups"][0]
    assert group["taskGroupId"] == task_group
    url = f"{PATH}/{quote(group['taskGroupId'], safe='')}/writing-redirect"
    params_by_reference = (
        {"attemptRef": "attempt-1", "attemptId": newest_id},
        {"attemptNumber": "10"},
        {"attemptId": oldest_id},
    )
    expected = {
        "taskGroupId": task_group,
        "taskCategory": "writing_task2",
        "taskRefId": task_ref,
        "attemptId": oldest_id,
        "groupAttemptNumber": 1,
        "analysisId": "report/old?draft",
        "route": f"/student/tests/writingTask2/result?set={quote(task_ref, safe='')}&analysisId=report%2Fold%3Fdraft",
    }
    for params in params_by_reference:
        response = await async_client.get(url, headers=headers, params=params)
        assert response.status_code == 200
        assert response.json() == expected
    assert expected["route"] == group["attempts"][1]["navigation"]["route"]

    latest = await async_client.get(url, headers=headers, params={"attemptRef": "missing"})
    assert latest.status_code == 200
    assert latest.json()["attemptId"] == newest_id
    assert latest.json()["analysisId"] == ""
    assert latest.json()["route"] == group["latestAttempt"]["navigation"]["route"]

    chart_group = quote(f"writing_task1::writing_task1::chart-{suffix}", safe="")
    chart = await async_client.get(f"{PATH}/{chart_group}/writing-redirect", headers=headers)
    assert chart.status_code == 200
    assert chart.json()["route"] == (
        f"/student/tests/writingTask1/result?set=chart-{suffix}&analysisId=chart-report"
    )

    reading_group = quote(f"reading_full_test::reading_full::reading-{suffix}", safe="")
    reading = await async_client.get(f"{PATH}/{reading_group}/writing-redirect", headers=headers)
    assert reading.status_code == 400
    assert reading.json() == {
        "message": "Writing redirect is only available for writing task groups."
    }
    stranger = create_access_token(f"redirect-{uuid4()}", "other@test.com", "student")
    response = await async_client.get(url, headers={"Authorization": f"Bearer {stranger}"})
    assert response.status_code == 404
    assert (await async_client.get(url)).status_code == 401
