import uuid

import pytest
from httpx import AsyncClient

from app.core.security import create_access_token
from app.infrastructure.database import db_manager


@pytest.mark.asyncio
async def test_admin_rbac_and_content_crud_parity(async_client: AsyncClient):
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:6]
    admin_id = f"usr_adm_{suffix}"
    stu_id = f"usr_stu_adm_{suffix}"

    await db["users"].insert_many(
        [
            {
                "_id": admin_id,
                "email": f"adm_{suffix}@test.com",
                "fullName": "Platform Admin",
                "role": "platform_admin",
                "isActive": True,
            },
            {
                "_id": stu_id,
                "email": f"stu_adm_{suffix}@test.com",
                "fullName": "Regular Student",
                "role": "student",
                "isActive": True,
            },
        ]
    )

    unit_id = f"unit_{suffix}"
    audio_id = f"aud_{suffix}"
    l_block_id = f"lblk_{suffix}"
    l_test_id = f"ltst_{suffix}"
    r_pass_id = f"rpas_{suffix}"
    r_block_id = f"rblk_{suffix}"
    r_test_id = f"rtst_{suffix}"
    w1_item_id = f"w1_{suffix}"
    w1_vis_id = f"w1vis_{suffix}"
    w2_item_id = f"w2_{suffix}"

    try:
        stu_token = create_access_token(stu_id, f"stu_adm_{suffix}@test.com", "student")
        adm_token = create_access_token(admin_id, f"adm_{suffix}@test.com", "platform_admin")
        adm_headers = {"Authorization": f"Bearer {adm_token}"}

        # 0. RBAC check: student cannot access /api/v1/admin/*
        res_forbidden = await async_client.get(
            "/api/v1/admin/reading",
            headers={"Authorization": f"Bearer {stu_token}"},
        )
        assert res_forbidden.status_code == 403

        # 1. Daily Units CRUD
        res_u_create = await async_client.post(
            "/api/v1/admin/daily-units",
            json={"_id": unit_id, "title": "Unit Test", "order": 99, "status": "draft", "tasks": []},
            headers=adm_headers,
        )
        assert res_u_create.status_code == 201
        res_u_put = await async_client.put(
            f"/api/v1/admin/daily-units/{unit_id}",
            json={"title": "Unit Test Updated", "status": "published"},
            headers=adm_headers,
        )
        assert res_u_put.status_code == 200
        assert res_u_put.json()["unit"]["title"] == "Unit Test Updated"
        res_u_del = await async_client.delete(
            f"/api/v1/admin/daily-units/{unit_id}",
            headers=adm_headers,
        )
        assert res_u_del.status_code == 200

        # 2. Listening Admin CRUD + Audio upload/stream/delete
        res_aud = await async_client.post(
            "/api/v1/admin/listening",
            data={"audioId": audio_id},
            files={"audio": ("test.mp3", b"ID3dummy-audio-bytes", "audio/mpeg")},
            headers=adm_headers,
        )
        assert res_aud.status_code == 201
        res_aud_list = await async_client.get("/api/v1/admin/listening", headers=adm_headers)
        assert res_aud_list.status_code == 200
        assert any(a["id"] == audio_id for a in res_aud_list.json()["items"])
        res_aud_stream = await async_client.get(
            f"/api/v1/admin/listening/{audio_id}/stream", headers=adm_headers
        )
        assert res_aud_stream.status_code in (200, 206)
        res_aud_del = await async_client.delete(
            f"/api/v1/admin/listening/{audio_id}", headers=adm_headers
        )
        assert res_aud_del.status_code == 200

        assert (
            await async_client.post(
                "/api/v1/admin/listening/blocks",
                json={"_id": l_block_id, "title": "Block"},
                headers=adm_headers,
            )
        ).status_code == 200
        assert (
            await async_client.get("/api/v1/admin/listening/blocks", headers=adm_headers)
        ).status_code == 200
        assert (
            await async_client.post(
                "/api/v1/admin/listening/tests",
                json={"_id": l_test_id, "title": "Test"},
                headers=adm_headers,
            )
        ).status_code == 200
        assert (
            await async_client.get("/api/v1/admin/listening/tests", headers=adm_headers)
        ).status_code == 200

        # 3. Reading Admin CRUD
        assert (
            await async_client.get("/api/v1/admin/reading", headers=adm_headers)
        ).status_code == 200
        assert (
            await async_client.post(
                "/api/v1/admin/reading/passages",
                json={"_id": r_pass_id, "title": "Passage"},
                headers=adm_headers,
            )
        ).status_code == 200
        assert (
            await async_client.get("/api/v1/admin/reading/passages", headers=adm_headers)
        ).status_code == 200
        assert (
            await async_client.post(
                "/api/v1/admin/reading/blocks",
                json={"_id": r_block_id, "title": "RBlock"},
                headers=adm_headers,
            )
        ).status_code == 200
        assert (
            await async_client.get("/api/v1/admin/reading/blocks", headers=adm_headers)
        ).status_code == 200
        assert (
            await async_client.post(
                "/api/v1/admin/reading/tests",
                json={"_id": r_test_id, "title": "RTest"},
                headers=adm_headers,
            )
        ).status_code == 200
        assert (
            await async_client.get("/api/v1/admin/reading/tests", headers=adm_headers)
        ).status_code == 200

        # 4. Writing Task 1 & 2 Admin CRUD
        assert (
            await async_client.get("/api/v1/admin/writing-task1", headers=adm_headers)
        ).status_code == 200
        assert (
            await async_client.post(
                "/api/v1/admin/writing-task1/items",
                json={"_id": w1_item_id, "topic": "Charts"},
                headers=adm_headers,
            )
        ).status_code == 200
        assert (
            await async_client.get("/api/v1/admin/writing-task1/items", headers=adm_headers)
        ).status_code == 200

        res_vis = await async_client.post(
            "/api/v1/admin/writing-task1/visuals",
            data={"imageId": w1_vis_id},
            files={"image": ("chart.png", b"\x89PNG\r\n\x1a\ndummy", "image/png")},
            headers=adm_headers,
        )
        assert res_vis.status_code == 201
        assert (
            await async_client.get("/api/v1/admin/writing-task1/visuals", headers=adm_headers)
        ).status_code == 200
        assert (
            await async_client.delete(
                f"/api/v1/admin/writing-task1/visuals/{w1_vis_id}", headers=adm_headers
            )
        ).status_code == 200

        assert (
            await async_client.get("/api/v1/admin/writing-task2", headers=adm_headers)
        ).status_code == 200
        assert (
            await async_client.post(
                "/api/v1/admin/writing-task2/items",
                json={"_id": w2_item_id, "topic": "Education"},
                headers=adm_headers,
            )
        ).status_code == 200
        assert (
            await async_client.get(
                f"/api/v1/admin/writing-task2/items/{w2_item_id}", headers=adm_headers
            )
        ).status_code == 200
        assert (
            await async_client.get("/api/v1/admin/writing-task2/items", headers=adm_headers)
        ).status_code == 200
        assert (
            await async_client.delete(
                f"/api/v1/admin/writing-task2/items/{w2_item_id}", headers=adm_headers
            )
        ).status_code == 200

        # 5. Admin Organizations CRUD (status defaults to 'all', PUT update)
        org_name = f"Org_{suffix}"
        res_org_create = await async_client.post(
            "/api/v1/admin/organizations",
            json={"name": org_name, "status": "inactive"},
            headers=adm_headers,
        )
        assert res_org_create.status_code == 201
        org_id = res_org_create.json()["organization"]["id"]

        res_org_list = await async_client.get(
            "/api/v1/admin/organizations", headers=adm_headers
        )
        assert res_org_list.status_code == 200
        assert res_org_list.json()["collection"] == "organizations"
        assert any(o["id"] == org_id for o in res_org_list.json()["organizations"])

        res_org_put = await async_client.put(
            f"/api/v1/admin/organizations/{org_id}",
            json={"status": "active"},
            headers=adm_headers,
        )
        assert res_org_put.status_code == 200
        assert res_org_put.json()["organization"]["status"] == "active"

        res_org_del = await async_client.delete(
            f"/api/v1/admin/organizations/{org_id}", headers=adm_headers
        )
        assert res_org_del.status_code == 200
    finally:
        await db["users"].delete_many({"_id": {"$in": [admin_id, stu_id]}})
        await db["daily_task_units"].delete_one({"_id": unit_id})
        await db["listening_audios"].delete_one({"_id": audio_id})
        await db["listening_blocks"].delete_one({"_id": l_block_id})
        await db["listening_tests"].delete_one({"_id": l_test_id})
        await db["reading_passages"].delete_one({"_id": r_pass_id})
        await db["reading_blocks"].delete_one({"_id": r_block_id})
        await db["reading_tests"].delete_one({"_id": r_test_id})
        await db["writing_task1_items"].delete_one({"_id": w1_item_id})
        await db["writing_task1_visuals"].delete_one({"_id": w1_vis_id})
        await db["writing_task2_items"].delete_one({"_id": w2_item_id})
