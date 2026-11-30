import asyncio
from datetime import UTC, date, datetime, timedelta

from bson import ObjectId
from httpx import AsyncClient

from app.core.security import create_access_token
from app.infrastructure.database import db_manager


async def test_heatmap_day_keeps_the_highest_total_and_preserves_other_days(
    async_client: AsyncClient,
):
    db = db_manager.get_database()
    user, other = ObjectId(), ObjectId()
    email = f"{user}@test.com"
    today = datetime.now(UTC).date()
    yesterday = today - timedelta(days=1)
    older = today - timedelta(days=1900)
    await db["users"].insert_many(
        [
            {
                "_id": user,
                "email": email,
                "role": "student",
                "isActive": True,
                "studyHeatmap": [
                    {"date": today.isoformat(), "minutesSpent": 12},
                    {"dateKey": today.isoformat(), "taskActiveMinutes": 18.5},
                    {"date": older.isoformat(), "minutesSpent": 99},
                ],
            },
            {"_id": other, "email": f"{other}@test.com", "role": "student", "isActive": True},
        ]
    )
    token = create_access_token(str(user), email, "student")
    headers = {"Authorization": f"Bearer {token}"}
    path = "/api/v1/users/me/heatmap/day"

    async def save(day: date, minutes: float):
        return await async_client.post(
            path,
            headers=headers,
            json={"date": day.isoformat(), "minutesSpent": minutes, "userId": str(other)},
        )

    replies = await asyncio.gather(
        *(
            save(day, minutes)
            for day, minutes in (
                (today, 8),
                (today, 33.25),
                (yesterday, 0),
                (today, 25),
                (yesterday, 10),
                (today, 7),
            )
        )
    )
    assert all(reply.status_code == 200 for reply in replies)
    same = (await save(today, 20)).json()
    assert same["minutesSpent"] == 33.3
    assert same["todayStudyLevel"] == 2
    assert same["entries"] == [
        {"date": yesterday.isoformat(), "minutesSpent": 10},
        {"date": today.isoformat(), "minutesSpent": 33.3},
    ]
    assert "studyHeatmap" not in await db["users"].find_one({"_id": other})
    assert (
        await async_client.post(
            path, headers=headers, json={"date": "2001-02-29", "minutesSpent": 1}
        )
    ).status_code == 400
    assert (await save(today, -1)).status_code == 400
    assert (await async_client.post(path, json={})).status_code == 401

    get_path = "/api/v1/users/me/heatmap"
    result = (await async_client.get(get_path, headers=headers)).json()
    assert result["userId"] == str(user)
    assert result["entries"] == same["entries"]
    assert result["today's study time"] == "33.3 minutes"
    assert result["totalMinutes"] == 43
    yearly = result["heatmap"]
    index = (today - date.fromisoformat(yearly["startDateKey"])).days
    assert yearly["activityData"][index] == 2
    assert yearly["visibilityData"][index] is True

    student_heatmap = (
        await async_client.get("/api/v1/students/me/study-activity/heatmap", headers=headers)
    ).json()
    assert student_heatmap["studentId"] == email
    assert student_heatmap["heatmap"] == yearly
    native = (await async_client.get(get_path, headers=headers, params={"daysBack": 7})).json()
    assert isinstance(native["heatmap"], list)
    assert native["totalMinutes"] == 43
    assert (
        await async_client.get(get_path, headers=headers, params={"year": 1500})
    ).status_code == 400
    leap = (await async_client.get(get_path, headers=headers, params={"year": 2024})).json()[
        "heatmap"
    ]
    assert sum(leap["visibilityData"]) == 366
    assert len(leap["monthTicks"]) == 12
    last_year = (await async_client.get(get_path, headers=headers, params={"year": 9999})).json()[
        "heatmap"
    ]
    assert sum(last_year["visibilityData"]) == 365


async def test_study_activity_aliases_accumulate_once_and_enforce_classroom_scope(
    async_client: AsyncClient,
):
    db = db_manager.get_database()
    teacher, classroom, org, student, other = (ObjectId() for _ in range(5))
    email = f"{student}@study.test"
    today = datetime.now(UTC).date().isoformat()
    await db["users"].insert_many(
        [
            {"_id": uid, "email": name, "role": role, "organizationId": org, "isActive": True}
            for uid, name, role in (
                (student, email, "student"),
                (other, f"{other}@study.test", "student"),
                (teacher, f"{teacher}@study.test", "teacher"),
            )
        ]
    )
    await db["classes"].insert_one(
        {"_id": classroom, "teacherId": str(teacher), "organizationId": org, "status": "active"}
    )
    await db["class_memberships"].insert_one(
        {
            "classId": classroom,
            "teacherId": str(teacher),
            "studentId": str(student),
            "status": "active",
        }
    )
    await db["studentanalytics"].insert_one(
        {"studentId": email, "ranges": {"week": {"bandChart": []}}}
    )
    student_headers = {
        "Authorization": f"Bearer {create_access_token(str(student), email, 'student', str(org))}"
    }
    teacher_headers = {
        "Authorization": f"Bearer {create_access_token(str(teacher), f'{teacher}@study.test', 'teacher', str(org))}"
    }
    self_root = "/api/v1/students/me/study-activity"
    email_root = f"/api/v1/students/{email.upper()}/study-activity"
    visit = await async_client.post(f"{self_root}/visit", headers=student_headers)
    assert visit.status_code == 200, visit.text
    assert visit.json() == {
        "message": "Visit tracked.",
        "studentId": email,
        "date": today,
        "entries": [{"date": today, "minutesSpent": 0}],
        "todaysStudyTimeMinutes": 0,
        "today's study time": "0 minutes",
        "today's study time :": "0 minutes",
        "level": 1,
    }
    assert (
        await async_client.post(f"{email_root}/visit", headers=teacher_headers)
    ).status_code == 200
    responses = await asyncio.gather(
        *(
            async_client.post(
                f"{self_root}/task-time",
                headers={**student_headers, "Idempotency-Key": "single-task"},
                json={"secondsSpent": 90},
            )
            for _ in range(4)
        ),
        async_client.post(
            f"{email_root}/task-time", headers=teacher_headers, json={"minutesSpent": 5}
        ),
        async_client.post(
            f"{email_root}/task-time", headers=teacher_headers, json={"minutesSpent": 3}
        ),
    )
    assert all(response.status_code == 200 for response in responses)
    assert all(response.json()["trackedMinutes"] == 1.5 for response in responses[:4])
    clash = await async_client.post(
        f"{self_root}/task-time",
        headers={**student_headers, "Idempotency-Key": "single-task"},
        json={"minutesSpent": 88},
    )
    assert clash.status_code == 409
    invalid = await async_client.post(
        f"{self_root}/task-time", headers=student_headers, json={"secondsSpent": -1}
    )
    assert invalid.status_code == 400

    read = await async_client.get(f"{email_root}/heatmap", headers=teacher_headers)
    assert read.status_code == 200
    assert read.json()["entries"] == [{"date": today, "minutesSpent": 9.5}]
    assert (
        await async_client.get(f"{email_root}/heatmap", headers=student_headers)
    ).status_code == 200
    denied = f"/api/v1/students/{other}@study.test/study-activity"
    assert (await async_client.post(f"{denied}/visit", headers=teacher_headers)).status_code == 403
    assert (
        await async_client.post(
            f"{denied}/task-time", headers=student_headers, json={"minutesSpent": 5}
        )
    ).status_code == 403
    assert (await async_client.get(f"{denied}/heatmap", headers=teacher_headers)).status_code == 403
    snapshot = await async_client.get(
        f"/api/v1/teacher/classes/{classroom}/students/{student}/analytics", headers=teacher_headers
    )
    assert snapshot.status_code == 200
    assert snapshot.json()["analytics"]["studyActivity"] == {
        "entries": [{"dateKey": today, "visited": True, "taskActiveMinutes": 9.5}]
    }
    assert snapshot.json()["analytics"]["ranges"] == {"week": {"bandChart": []}}
    assert (await db["users"].find_one({"_id": other})).get("studyHeatmap") is None
