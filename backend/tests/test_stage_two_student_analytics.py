from datetime import UTC, datetime, timedelta

from bson import ObjectId
from httpx import AsyncClient

from app.core.security import create_access_token
from app.infrastructure.database import db_manager


async def test_student_analytics_replays_owned_attempts_and_study_minutes(
    async_client: AsyncClient,
):
    db = db_manager.get_database()
    student, other, unit = (ObjectId() for _ in range(3))
    now = datetime.now(UTC)
    today = now.date()
    yesterday = today - timedelta(days=1)
    older = today - timedelta(days=45)
    email = f"{student}@test.com"
    await db["users"].insert_one(
        {
            "_id": student,
            "role": "student",
            "email": email,
            "studyHeatmap": [
                {"date": today.isoformat(), "minutesSpent": 12.2},
                {"date": today.isoformat(), "minutesSpent": 14.5},
                {"dateKey": yesterday.isoformat(), "taskActiveMinutes": 20},
                {"date": older.isoformat(), "minutesSpent": 30},
            ],
        }
    )
    await db["daily_task_units"].insert_one(
        {
            "_id": unit,
            "status": "published",
            "title": "Sample unit",
            "order": 1,
            "tasks": [
                {"taskType": "reading", "taskRefId": "reading-sample"},
                {"taskType": "listening", "taskRefId": "untouched"},
            ],
        }
    )
    daily = {
        "studentUserId": str(student),
        "taskType": "reading",
        "taskRefId": "reading-sample",
        "status": "completed",
        "attemptCategory": "daily",
        "unitId": str(unit),
    }
    await db["student_task_attempts"].insert_many(
        [
            {
                **daily,
                "attemptNumber": 1,
                "submittedAt": now - timedelta(days=2),
                "score": {"band": 6, "percentage": 70},
            },
            {
                **daily,
                "attemptNumber": 2,
                "submittedAt": now,
                "score": {"band": 8, "percentage": 90},
                "payload": {
                    "evaluation": {
                        "incorrectItems": [
                            {"blockType": "matching_headings", "studentAnswer": "private"}
                        ]
                    }
                },
            },
            {
                "studentUserId": str(student),
                "taskType": "writing_task1",
                "status": "completed",
                "submittedAt": now - timedelta(days=1),
                "payload": {
                    "analysis": {
                        "criteriaScores": {"lexicalResource": 5},
                        "diagnosis": {"grammarIssues": ["one", "two"]},
                    }
                },
            },
            {
                "studentUserId": str(student),
                "taskType": "listening",
                "status": "completed",
                "submittedAt": now - timedelta(days=45),
                "score": {"band": 5},
            },
            {
                "studentUserId": str(other),
                "taskType": "reading",
                "status": "completed",
                "submittedAt": now,
                "score": {"band": 1},
            },
            {**daily, "submittedAt": now, "status": "in_progress", "score": {"band": 1}},
        ]
    )
    path = "/api/v1/students/me/analytics"
    headers = {"Authorization": f"Bearer {create_access_token(str(student), email, 'student')}"}
    try:
        response = await async_client.get(path, headers=headers)
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["summary"] == {
            "totalStudyMinutes": 35,
            "tasksCompleted": 3,
            "averageBand": 7,
            "averageAccuracy": 80,
            "currentStreak": 2,
        }
        assert data["bandByDay"][-1]["band"] == 8
        assert data["bandByDay"][-2]["band"] == 0
        assert data["timeSpent"][-1]["minutes"] == 14.5
        assert data["weakSections"]["reading"][0]["label"] == "Matching questions"
        assert data["weakSections"]["writing_task1"][0]["mistakes"] == 2
        assert "Grammar Accuracy" in data["aiInsight"]["text"]
        assert "private" not in response.text
        units = [item for item in data["dailyUnitScores"] if item["unitId"] == str(unit)]
        assert [item["band"] for item in units] == [8, None]
        assert [item["hasAttempt"] for item in units] == [True, False]
        month = (await async_client.get(path, headers=headers, params={"range": "month"})).json()
        assert month["period"] == "month" and len(month["bandByDay"]) == 30
        lifetime = (await async_client.get(path, headers=headers, params={"period": "all"})).json()
        assert lifetime["period"] == "lifetime" and lifetime["summary"]["tasksCompleted"] == 4
        assert lifetime["summary"]["totalStudyMinutes"] == 65
        assert (await async_client.get(path)).status_code == 401
        teacher = create_access_token("teacher-analytics", "teacher@test.com", "teacher")
        assert (
            await async_client.get(path, headers={"Authorization": f"Bearer {teacher}"})
        ).status_code == 403
    finally:
        await db["daily_task_units"].delete_one({"_id": unit})
