from datetime import UTC, datetime
from uuid import uuid4

from bson import ObjectId
from httpx import AsyncClient

from app.core.security import create_access_token
from app.infrastructure.database import db_manager

ADMIN = "/api/v1/admin"


def auth(user_id: str, role: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {create_access_token(user_id, f'{user_id}@example.com', role)}"
    }


async def test_admin_status_and_curriculum_require_an_active_platform_admin(
    async_client: AsyncClient,
):
    db = db_manager.get_database()
    administrator, teacher, disabled = ObjectId(), ObjectId(), ObjectId()
    ids = [administrator, teacher, disabled]
    await db["users"].insert_many(
        [
            {"_id": user_id, "role": role, "email": f"{user_id}@example.com", "isActive": active}
            for user_id, role, active in (
                (administrator, "platform_admin", True),
                (teacher, "teacher", True),
                (disabled, "platform_admin", False),
            )
        ]
    )
    try:
        routes = (f"{ADMIN}/status", f"{ADMIN}/daily-units", f"{ADMIN}/daily-units/sources")
        for path in routes:
            assert (await async_client.get(path)).status_code == 401
            assert (
                await async_client.get(path, headers=auth(str(teacher), "platform_admin"))
            ).status_code == 403
            assert (
                await async_client.get(path, headers=auth(str(disabled), "platform_admin"))
            ).status_code == 401
        response = await async_client.get(
            f"{ADMIN}/status", headers=auth(f"absent-{uuid4().hex}", "platform_admin")
        )
        assert response.status_code == 403

        headers = auth(str(administrator), "platform_admin")
        response = await async_client.get(f"{ADMIN}/status", headers=headers)
        assert response.status_code == 200
        status = response.json()
        assert status["sections"] == [
            {"key": "daily-units", "label": "Daily Units", "path": f"{ADMIN}/daily-units"}
        ]
        assert (
            await async_client.get(status["sections"][0]["path"], headers=headers)
        ).status_code == 200
        assert (
            await async_client.get("/api/v1/super-admin/unused", headers=headers)
        ).status_code == 404
    finally:
        await db["users"].delete_many({"_id": {"$in": ids}})


async def test_admin_curriculum_lists_ordered_units_and_sources_including_drafts(
    async_client: AsyncClient,
):
    db = db_manager.get_database()
    suffix = uuid4().hex
    administrator, draft, published, prompt1, prompt2 = (ObjectId() for _ in range(5))
    reading, listening = f"reading-{suffix}", f"listening-{suffix}"
    stamp = datetime(2026, 11, 1, 12, 30, tzinfo=UTC)
    await db["users"].insert_one(
        {
            "_id": administrator,
            "role": "platform_admin",
            "email": f"{administrator}@example.com",
            "isActive": True,
        }
    )
    try:
        await db["daily_task_units"].insert_many(
            [
                {
                    "_id": draft,
                    "title": "Draft unit",
                    "order": 2,
                    "status": "draft",
                    "createdAt": stamp,
                    "tasks": [
                        {"taskType": "listening", "taskRefId": listening, "order": 2},
                        {"taskType": "reading", "taskRefId": reading, "order": 1},
                    ],
                },
                {"_id": published, "title": "Published unit", "order": 1, "status": "published"},
            ]
        )
        await db["reading_tests"].insert_one(
            {"_id": reading, "title": "  Reading   sample  ", "status": "draft"}
        )
        await db["listening_tests"].insert_one(
            {
                "_id": listening,
                "module": "academic",
                "status": "published",
                "updatedAt": stamp,
                "parts": [{"answer": "hidden"}],
            }
        )
        await db["writing_task1_items"].insert_one(
            {
                "_id": prompt1,
                "questionTopic": "A map",
                "visualType": "map",
                "status": "draft",
                "createdAt": stamp,
            }
        )
        await db["writing_task2_items"].insert_one(
            {
                "_id": prompt2,
                "questionTopic": "Transport",
                "essayType": "opinion",
                "sampleAnswer": "hidden",
            }
        )
        headers = auth(str(administrator), "platform_admin")
        response = await async_client.get(f"{ADMIN}/daily-units", headers=headers)
        assert response.status_code == 200
        payload = response.json()
        assert payload["collection"] == "daily_task_units"
        assert payload["count"] == len(payload["units"])
        units = [unit for unit in payload["units"] if unit["_id"] in {str(draft), str(published)}]
        assert [unit["_id"] for unit in units] == [str(published), str(draft)]
        assert units[1]["status"] == "draft"
        assert units[1]["createdAt"] == "2026-11-01T12:30:00.000Z"
        assert units[1]["updatedAt"] is None
        assert units[1]["tasksCount"] == 2
        assert [task["taskRefId"] for task in units[1]["tasks"]] == [reading, listening]

        response = await async_client.get(f"{ADMIN}/daily-units/sources", headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert data["collections"]["writingTask2Items"] == "writing_task2_items"
        sources = data["sources"]
        reading_row = next(row for row in sources["reading"] if row["_id"] == reading)
        assert reading_row["title"] == "Reading sample"
        assert reading_row["status"] == "draft"
        listening_row = next(row for row in sources["listening"] if row["_id"] == listening)
        assert listening_row["title"] == listening
        assert listening_row["updatedAt"] == "2026-11-01T12:30:00.000Z"
        assert "parts" not in listening_row
        task1_row = next(row for row in sources["writing_task1"] if row["_id"] == str(prompt1))
        assert task1_row["visualType"] == "map"
        task2_row = next(row for row in sources["writing_task2"] if row["_id"] == str(prompt2))
        assert task2_row["essayType"] == "opinion"
        assert task2_row["status"] == "draft"
        assert "sampleAnswer" not in task2_row
    finally:
        await db["daily_task_units"].delete_many({"_id": {"$in": [draft, published]}})
        await db["reading_tests"].delete_one({"_id": reading})
        await db["listening_tests"].delete_one({"_id": listening})
        await db["writing_task1_items"].delete_one({"_id": prompt1})
        await db["writing_task2_items"].delete_one({"_id": prompt2})
        await db["users"].delete_one({"_id": administrator})
