import asyncio
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from bson import ObjectId
from httpx import AsyncClient, Response

from app.core.security import create_access_token
from app.infrastructure.database import db_manager

PATH = "/api/v1/students/me/daily-tasks/attempts"


async def test_listening_question_family_locks_after_band_zero(async_client: AsyncClient):
    db = db_manager.get_database()
    student = str(ObjectId())
    first, second = f"00-first-{student}", f"01-second-{student}"
    await db["users"].insert_one(
        {"_id": ObjectId(student), "email": f"{student}@test.com", "role": "student"}
    )
    await db["listening_blocks"].insert_many(
        [{"_id": ref, "blockType": "form_completion"} for ref in (first, second)]
    )
    attempts = db["student_task_attempts"]
    await attempts.insert_many(
        [
            {
                "studentUserId": student,
                "taskType": "listening",
                "taskRefId": ref,
                "sourceType": "listening_question_family",
                "attemptCategory": "additional",
                "status": "completed",
                "score": {"band": band},
                "payload": {"practiceKey": "gap_fill"},
            }
            for ref, band in ((first, 0.0), (second, 7.0))
        ]
    )
    catalog = "/api/v1/listening-blocks/practice?practiceKey=gap_fill&blockType=form_completion"
    try:
        response = await async_client.get(catalog, headers=_headers(student))
        assert response.status_code == 200, response.text
        statuses = {row["_id"]: row["progressStatus"] for row in response.json()["blocks"]}
        assert [statuses[first], statuses[second]] == ["available", "locked"]
    finally:
        await db["listening_blocks"].delete_many({"_id": {"$in": [first, second]}})
        await attempts.delete_many({"studentUserId": student})
        await db["users"].delete_one({"_id": ObjectId(student)})


def _headers(user: str, role: str = "student", key: str | None = None) -> dict[str, str]:
    token = create_access_token(user, f"{user}@test.com", role)
    headers = {"Authorization": f"Bearer {token}"}
    if key:
        headers["Idempotency-Key"] = key
    return headers


async def test_daily_tasks_unlock_in_order(async_client: AsyncClient):
    db = db_manager.get_database()
    student, unit = ObjectId(), ObjectId()
    email = f"{student}@test.com"
    first = {"taskType": "reading", "taskRefId": f"reading-{unit}"}
    second = {"taskType": "listening", "taskRefId": f"listening-{unit}"}
    await db["users"].insert_one(
        {"_id": student, "role": "student", "email": email, "createdAt": datetime.now(UTC)}
    )
    await db["daily_task_units"].insert_one(
        {
            "_id": unit,
            "title": "Sequential tasks",
            "status": "published",
            "order": 0,
            "tasks": [first, second],
        }
    )
    headers = _headers(str(student))

    def statuses(response: Response) -> list[str]:
        current = next(item for item in response.json()["units"] if item["unitId"] == str(unit))
        return [task["status"] for task in current["tasks"]]

    try:
        initial = await async_client.get(PATH.removesuffix("/attempts"), headers=headers)
        assert initial.status_code == 200, initial.text
        assert statuses(initial) == ["pending", "locked"]

        locked = await async_client.post(PATH, headers=headers, json=second)
        assert locked.status_code == 403, locked.text

        completed_first = await async_client.post(PATH, headers=headers, json=first)
        assert completed_first.status_code == 201, completed_first.text
        assert statuses(completed_first) == ["completed", "pending"]

        completed_second = await async_client.post(PATH, headers=headers, json=second)
        assert completed_second.status_code == 201, completed_second.text
        assert statuses(completed_second) == ["completed", "completed"]
    finally:
        await db["student_task_attempts"].delete_many({"studentUserId": str(student)})
        await db["student_unit_progress"].delete_many({"studentUserId": str(student)})
        await db["daily_task_units"].delete_one({"_id": unit})
        await db["users"].delete_one({"_id": student})


async def test_daily_submission_uses_server_time_and_allocates_attempt_numbers(
    async_client: AsyncClient,
):
    db = db_manager.get_database()
    student, unit, future = (ObjectId() for _ in range(3))
    now = datetime.now(UTC)
    task_ref = f"reading-{student}"
    task = {"taskType": "reading", "taskRefId": task_ref}
    await db["users"].insert_one(
        {"_id": student, "role": "student", "email": f"{student}@test.com", "createdAt": now}
    )
    await db["daily_task_units"].insert_many(
        [
            {"_id": unit, "title": "First", "status": "published", "order": 1, "tasks": [task]},
            {
                "_id": future,
                "title": "Future",
                "status": "published",
                "order": 2,
                "tasks": [{**task, "taskRefId": f"future-{student}"}],
            },
        ]
    )
    try:
        headers = _headers(str(student))
        assert (await async_client.post(PATH, headers=headers, json={})).status_code == 400
        assert (
            await async_client.post(
                PATH, headers=_headers(f"teacher-{student}", "teacher"), json=task
            )
        ).status_code == 403
        assert (
            await async_client.post(
                PATH,
                headers=headers,
                json={**task, "taskRefId": f"future-{student}", "attemptCategory": "daily"},
            )
        ).status_code == 403
        assert (
            await async_client.post(
                PATH,
                headers=headers,
                json={**task, "taskRefId": "missing", "attemptCategory": "daily"},
            )
        ).status_code == 404
        sent = {
            **task,
            "score": {"band": 6.7, "percentage": 80},
            "submitReason": "page-hide",
            "submittedAt": "2000-01-01T00:00:00.000Z",
            "totalTimeSpentSeconds": 300,
        }
        first = await async_client.post(PATH, headers=headers, json=sent)
        assert first.status_code == 201, first.text
        response = first.json()
        attempt = response["attempt"]
        assert response["message"] == "Task attempt saved successfully."
        assert attempt["attemptCategory"] == "daily"
        assert attempt["unitId"] == str(unit)
        assert attempt["score"]["band"] == 6.5
        assert attempt["isAutoSubmitted"] is True
        assert datetime.fromisoformat(attempt["submittedAt"]) >= now - timedelta(milliseconds=1)
        assert (
            next(item for item in response["units"] if item["unitId"] == str(unit))["status"]
            == "completed"
        )
        replay = await async_client.post(PATH, headers=headers, json=sent)
        assert replay.json()["attempt"]["id"] == attempt["id"]

        unique = await asyncio.gather(
            *[
                async_client.post(
                    PATH, headers=_headers(str(student), key=f"attempt-{index}"), json=task
                )
                for index in range(5)
            ]
        )
        assert all(result.status_code == 201 for result in unique)
        assert sorted(result.json()["attempt"]["attemptNumber"] for result in unique) == [
            2,
            3,
            4,
            5,
            6,
        ]
        conflicting = await async_client.post(
            PATH,
            headers=_headers(str(student), key="attempt-0"),
            json={**task, "taskLabel": "changed"},
        )
        assert conflicting.status_code == 409
        saved = await db["student_unit_progress"].find_one(
            {"studentUserId": str(student), "unitId": str(unit)}
        )
        assert saved["attemptsCount"] == 6
        assert (
            await db["student_task_attempts"].count_documents({"studentUserId": str(student)}) == 6
        )
    finally:
        await db["daily_task_units"].delete_many({"_id": {"$in": [unit, future]}})


async def test_practice_sequence_and_verified_writing_band(async_client: AsyncClient):
    db = db_manager.get_database()
    student = f"student-{uuid4().hex}"
    other = f"student-{uuid4().hex}"
    first, last, unrelated = (ObjectId() for _ in range(3))
    report, wrong_report = (ObjectId() for _ in range(2))
    passages = [f"passage-{uuid4().hex}" for _ in range(2)]
    blocks = [f"block-{passage}" for passage in passages]
    start = datetime(1970, 1, 1, tzinfo=UTC)
    await db["reading_passages"].insert_many(
        [
            {
                "_id": ref,
                "status": "published",
                "book": 0,
                "test": 0,
                "passageNumber": index,
                "createdAt": start,
            }
            for index, ref in enumerate(passages, 1)
        ]
    )
    await db["reading_blocks"].insert_many(
        [
            {
                "_id": block,
                "passageId": ref,
                "status": "published",
                "questionFamily": "binary_judgement",
            }
            for block, ref in zip(blocks, passages, strict=True)
        ]
    )
    await db["writing_task1_items"].insert_many(
        [
            {
                "_id": ref,
                "status": "published",
                "visualType": f"kind-{student}",
                "createdAt": start + timedelta(days=index),
            }
            for index, ref in enumerate([first, last, unrelated])
        ]
    )
    await db["writing_task1_analyses"].insert_many(
        [
            {
                "_id": report,
                "studentUserId": student,
                "taskRefId": str(first),
                "status": "completed",
                "overallBand": 6.5,
            },
            {
                "_id": wrong_report,
                "studentUserId": other,
                "taskRefId": str(first),
                "status": "completed",
                "overallBand": 9,
            },
        ]
    )
    headers = _headers(student)
    practice = {
        "taskType": "reading",
        "attemptCategory": "additional",
        "sourceType": "reading_question_family",
        "payload": {"submission": {"practiceKey": "tfng"}},
    }
    writing = {
        "taskType": "writing_task1",
        "attemptCategory": "additional",
        "sourceType": "writing_task1_extra",
        "score": {"band": 9},
    }
    try:
        reading_catalog = (
            "/api/v1/reading/practice?questionFamilies=binary_judgement&practiceKey=tfng"
        )
        reading_before = await async_client.get(reading_catalog, headers=headers)
        assert reading_before.status_code == 200, reading_before.text
        reading_statuses = {
            item["passageId"]: item["progressStatus"] for item in reading_before.json()["groups"]
        }
        assert [reading_statuses[ref] for ref in passages] == ["available", "locked"]

        second_practice = {**practice, "taskRefId": passages[1]}
        assert (
            await async_client.post(PATH, headers=headers, json=second_practice)
        ).status_code == 403
        for band in (0.0, 6.0):
            retry = await async_client.post(
                PATH,
                headers=headers,
                json={**practice, "taskRefId": passages[0], "score": {"band": band}},
            )
            assert retry.status_code == 201, retry.text
            blocked = await async_client.post(PATH, headers=headers, json=second_practice)
            assert blocked.status_code == 403, blocked.text
        unlock = await async_client.post(
            PATH,
            headers=headers,
            json={**practice, "taskRefId": passages[0], "score": {"band": 6.5}},
        )
        assert unlock.status_code == 201, unlock.text
        assert set(unlock.json()) == {"message", "attempt"}
        reading_after = await async_client.get(reading_catalog, headers=headers)
        reading_statuses = {
            item["passageId"]: item["progressStatus"] for item in reading_after.json()["groups"]
        }
        assert [reading_statuses[ref] for ref in passages] == ["completed", "available"]
        assert (
            await async_client.post(PATH, headers=headers, json=second_practice)
        ).status_code == 201
        assert (
            await async_client.post(
                PATH, headers=headers, json={**practice, "taskRefId": "missing"}
            )
        ).status_code == 404

        first_prompt = {**writing, "taskRefId": str(first)}
        last_prompt = {**writing, "taskRefId": str(last)}
        writing_catalog = f"/api/v1/writing-task1/items?visualType=kind-{student}"
        writing_before = await async_client.get(writing_catalog, headers=headers)
        assert writing_before.status_code == 200, writing_before.text
        assert [item["progressStatus"] for item in writing_before.json()["items"]] == [
            "available",
            "locked",
            "locked",
        ]
        assert (await async_client.post(PATH, headers=headers, json=last_prompt)).status_code == 403
        unverified = await async_client.post(
            PATH,
            headers=headers,
            json={**first_prompt, "sourceRefs": {"writingTask1AnalysisId": str(wrong_report)}},
        )
        assert unverified.status_code == 201, unverified.text
        assert unverified.json()["attempt"]["score"]["band"] == 0
        assert (await async_client.post(PATH, headers=headers, json=last_prompt)).status_code == 403
        verified = await async_client.post(
            PATH,
            headers=headers,
            json={**first_prompt, "sourceRefs": {"writingTask1AnalysisId": str(report)}},
        )
        assert verified.status_code == 201, verified.text
        assert verified.json()["attempt"]["score"]["band"] == 6.5
        writing_after = await async_client.get(writing_catalog, headers=headers)
        assert [item["progressStatus"] for item in writing_after.json()["items"]] == [
            "completed",
            "available",
            "locked",
        ]
        other_student = await async_client.get(writing_catalog, headers=_headers(other))
        assert [item["progressStatus"] for item in other_student.json()["items"]] == [
            "available",
            "locked",
            "locked",
        ]
        assert (await async_client.post(PATH, headers=headers, json=last_prompt)).status_code == 201
    finally:
        await db["reading_passages"].delete_many({"_id": {"$in": passages}})
        await db["reading_blocks"].delete_many({"_id": {"$in": blocks}})
        await db["writing_task1_items"].delete_many({"_id": {"$in": [first, last, unrelated]}})
