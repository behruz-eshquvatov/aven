from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from httpx import AsyncClient

from app.core.security import create_access_token
from app.infrastructure.database import db_manager
from app.modules.examinations.infrastructure.catalog_repository import PyMongoCatalogRepository


@pytest.fixture
async def listening_part_records(async_client: AsyncClient):
    queries: list[tuple[str, dict[str, Any]]] = []
    yield queries
    db = db_manager.get_database()
    for collection, query in reversed(queries):
        await db[collection].delete_many(query)


async def test_listening_part_returns_ordered_metadata_and_owned_progress(
    async_client: AsyncClient, listening_part_records: list[tuple[str, dict[str, Any]]]
):
    suffix = uuid4().hex
    test_id = f"listening-part-{suffix}"
    student_id = f"student-{suffix}"
    early, late = f"{test_id}_1-2", f"{test_id}_3-4"
    audio_ref = f"shared-audio-{suffix}"
    part_one = f"{test_id}::part:1"
    submitted = datetime(2026, 1, 4, tzinfo=UTC)
    path = f"/api/v1/listening-tests/{test_id}/parts"
    db = db_manager.get_database()
    listening_part_records.extend(
        [
            ("listening_tests", {"_id": test_id}),
            ("listening_blocks", {"_id": {"$in": [early, late]}}),
            ("listening_audios", {"_id": audio_ref}),
            ("student_task_attempts", {"taskRefId": {"$in": [part_one, f"{test_id}::part:2"]}}),
        ]
    )
    oldest = await db["listening_tests"].find_one(
        {"status": "published", "createdAt": {"$type": "date"}},
        {"createdAt": 1},
        sort=[("createdAt", 1)],
    )
    created_at = (
        oldest["createdAt"] - timedelta(days=1) if oldest else datetime(1900, 1, 1, tzinfo=UTC)
    )
    await db["listening_tests"].insert_one(
        {
            "_id": test_id,
            "status": "published",
            "title": "Listening Practice",
            "module": "academic",
            "createdAt": created_at,
            "parts": [
                {"partNumber": 2, "questionRange": {"start": 5, "end": 8}, "blocks": []},
                {
                    "partNumber": 1,
                    "blocks": [
                        {"blockId": late, "order": 2},
                        {"blockId": early, "order": 1, "audioRef": audio_ref},
                        {"blockId": f"other-{suffix}_1-2", "order": 0},
                    ],
                },
                {"partNumber": 3, "blocks": []},
            ],
        }
    )
    await db["listening_blocks"].insert_many(
        [
            {
                "_id": early,
                "questionFamily": "gap_fill",
                "display": {"title": "First block"},
                "instruction": {"text": "Listen carefully", "answer": "private"},
                "questions": [{"number": 1, "answer": "private"}],
            },
            {"_id": late, "questions": ["a", "b"]},
        ]
    )
    await db["listening_audios"].insert_one({"_id": audio_ref, "audioData": b"test"})
    base = {
        "studentUserId": student_id,
        "taskType": "listening",
        "sourceType": "listening_part",
        "attemptCategory": "additional",
        "status": "completed",
        "taskRefId": part_one,
        "submittedAt": submitted,
        "attemptNumber": 3,
        "score": {"band": 6.5},
    }
    await db["student_task_attempts"].insert_many(
        [
            base,
            {**base, "attemptNumber": 2, "submittedAt": submitted - timedelta(days=1)},
            {
                **base,
                "attemptNumber": 5,
                "submittedAt": submitted + timedelta(days=2),
                "score": {"band": 0},
            },
            {
                **base,
                "attemptNumber": 4,
                "sourceType": "listening_full",
                "submittedAt": submitted + timedelta(days=1),
            },
            {**base, "taskRefId": f"{test_id}::part:2", "studentUserId": f"unrelated-{suffix}"},
        ]
    )
    token = create_access_token(student_id, "listening@example.com", "student")
    headers = {"Authorization": f"Bearer {token}"}
    response = await async_client.get(f"{path}/1", headers=headers, params={"status": "published"})
    assert response.status_code == 200
    data = response.json()
    assert data["test"] == {
        "_id": test_id,
        "title": "Listening Practice",
        "module": "academic",
        "status": "published",
    }
    part = data["part"]
    assert part["taskId"] == f"{test_id}::1"
    assert part["taskRefId"] == part_one
    assert part["questionRange"] == {"start": 1, "end": 4}
    assert [block["blockId"] for block in part["blocks"]] == [early, late]
    assert part["blocks"][0]["audioId"] == audio_ref
    assert part["blocks"][0]["hasAudio"] is True
    assert part["blocks"][1]["hasAudio"] is False
    assert part["blocks"][0]["instruction"] == {"text": "Listen carefully"}
    assert "questions" not in part["blocks"][0]
    assert part["blocks"][0]["questionsCount"] == 1
    assert part["blocks"][1]["questionsCount"] == 2
    assert part["progression"] == {
        "sequenceOrder": 1,
        "status": "completed",
        "accessStatus": "unlocked",
        "isLocked": False,
        "isAvailable": False,
        "isCompleted": True,
        "completedAt": "2026-01-04T00:00:00.000Z",
        "latestAttemptNumber": 5,
    }
    second = await async_client.get(f"{path}/2", headers=headers)
    assert second.json()["part"]["progression"]["status"] == "available"
    third = await async_client.get(f"{path}/3", headers=headers)
    assert third.json()["part"]["progression"]["status"] == "locked"
    catalog = await async_client.get("/api/v1/listening-tests/part-groups", headers=headers)
    assert catalog.status_code == 200, catalog.text
    assert [
        group["progressStatus"] for group in catalog.json()["groups"] if group["testId"] == test_id
    ] == ["completed", "available", "locked"]
    full_detail = await async_client.get(
        f"/api/v1/listening-tests/{test_id}", headers=headers, params={"partNumber": 3}
    )
    assert full_detail.status_code == 200, full_detail.text
    assert full_detail.json()["test"]["progressStatus"] == "locked"
    anonymous = await async_client.get(f"{path}/1")
    assert anonymous.json()["part"]["progression"]["latestAttemptNumber"] is None
    assert anonymous.json()["part"]["progression"]["status"] == "locked"
    assert (await async_client.get(f"{path}/0")).status_code == 400
    assert (await async_client.get(f"{path}/8")).status_code == 404
    assert (await async_client.get(f"{path}/1", params={"status": "draft"})).status_code == 404


async def test_listening_block_collection_uses_older_spelling_only_when_it_has_documents():
    modern = AsyncMock(return_value=None)
    older = AsyncMock(return_value={"_id": "legacy"})
    db = MagicMock()
    db.__getitem__.side_effect = {
        "listening_blocks": MagicMock(find_one=modern),
        "listeninig_blocks": MagicMock(find_one=older),
    }.__getitem__
    repository = PyMongoCatalogRepository(db)
    assert await repository.resolve_listening_blocks_collection() == "listeninig_blocks"
    older.return_value = None
    assert await repository.resolve_listening_blocks_collection() == "listening_blocks"
