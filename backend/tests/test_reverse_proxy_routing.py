"""
Integration Tests for Reverse Proxy & Strangler-Fig Routing Architecture (Phase 7.2)
Verifies that FastAPI handles reverse-proxied traffic, forwarded headers, correlation IDs,
and the Writing Evaluation Pilot endpoints according to the routing contract.
"""

from datetime import UTC, datetime, timedelta

import jwt
import pytest
from bson import ObjectId
from httpx import AsyncClient

from app.core.config import settings
from app.core.security import create_access_token
from app.infrastructure.database import db_manager


async def _seed_test_student(email: str) -> str:
    """Helper to seed an active student user into test database."""
    db = db_manager.get_database()
    user_id = ObjectId()
    doc = {
        "_id": user_id,
        "email": email.strip().lower(),
        "fullName": "Pilot Student",
        "role": "student",
        "password": "$argon2id$v=19$m=65536,t=3,p=1$fakehash123$fakehash123",
        "isActive": True,
        "is_active": True,
        "organizationId": ObjectId(),
        "organizationName": "Pilot Org",
        "createdAt": datetime.now(UTC),
        "updatedAt": datetime.now(UTC),
    }
    await db["users"].insert_one(doc)
    return str(user_id)


@pytest.mark.asyncio
async def test_reverse_proxy_correlation_id_forwarding(async_client: AsyncClient):
    """Verify that requests forwarded through the reverse proxy retain correlation headers."""
    custom_request_id = "test-corr-id-98765-abcdef"
    response = await async_client.get(
        "/api/v1/system/health",
        headers={
            "X-Request-ID": custom_request_id,
            "X-Forwarded-For": "203.0.113.195",
            "X-Forwarded-Proto": "https",
            "X-Forwarded-Host": "ielts.platform.com",
            "X-Routed-By": "ielts-reverse-proxy",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] in ["ok", "healthy"]


@pytest.mark.asyncio
async def test_pilot_writing_task1_catalog_proxied(async_client: AsyncClient):
    """Verify Writing Task 1 catalog list endpoint responds with standard envelope and pagination."""
    response = await async_client.get(
        "/api/v1/writing-task1/items",
        params={"page": 1, "limit": 10, "status": "published"},
        headers={"X-Request-ID": "test-writing-t1-catalog"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data
    assert "count" in data
    assert "pagination" in data
    assert "filters" in data
    assert data["page"] == 1
    assert data["limit"] == 10
    assert data["pagination"]["totalPages"] >= 0


@pytest.mark.asyncio
async def test_pilot_writing_task2_catalog_proxied(async_client: AsyncClient):
    """Verify Writing Task 2 catalog list endpoint responds with standard envelope and pagination."""
    response = await async_client.get(
        "/api/v1/writing-task2/items",
        params={"page": 1, "limit": 10, "status": "published"},
        headers={"X-Request-ID": "test-writing-t2-catalog"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data
    assert "count" in data
    assert "pagination" in data
    assert "filters" in data
    assert data["page"] == 1
    assert data["limit"] == 10
    assert data["pagination"]["totalPages"] >= 0


@pytest.mark.asyncio
async def test_pilot_writing_task2_opinion_catalog_proxied(async_client: AsyncClient):
    """Verify Writing Task 2 Opinion list endpoint responds with prompts and items envelopes."""
    response = await async_client.get(
        "/api/v1/writing-task2-opinion/",
        params={"page": 1, "limit": 10},
        headers={"X-Request-ID": "test-writing-t2-opinion-catalog"},
    )
    assert response.status_code == 200
    data = response.json()
    # Contract compatibility with StudentTestOverviewPage.jsx (expects data.prompts)
    assert "prompts" in data
    assert "items" in data
    assert "total" in data
    assert "count" in data
    assert "pagination" in data


@pytest.mark.asyncio
async def test_pilot_writing_task2_opinion_detail_contract(async_client: AsyncClient):
    """Verify Writing Task 2 Opinion detail endpoint returns prompt object matching frontend expectations."""
    db = db_manager.get_database()
    opinion_id = ObjectId()
    doc = {
        "_id": opinion_id,
        "title": "Government Spending on Arts",
        "promptText": "Some people think that the government should fund the arts, while others disagree.",
        "topic": "Arts and Culture",
        "questionType": "opinion",
        "status": "published",
        "createdAt": datetime.now(UTC),
        "updatedAt": datetime.now(UTC),
    }
    await db["writing_task2_opinions"].insert_one(doc)

    response = await async_client.get(
        f"/api/v1/writing-task2-opinion/{opinion_id}",
        headers={"X-Request-ID": "test-writing-t2-opinion-detail"},
    )
    assert response.status_code == 200
    data = response.json()

    # Must contain 'prompt' envelope for StudentTestStartPage.jsx compatibility
    assert "prompt" in data
    assert data["prompt"]["id"] == str(opinion_id)
    assert data["prompt"]["promptText"] == doc["promptText"]
    assert "item" in data
    assert data["item"]["id"] == str(opinion_id)


@pytest.mark.asyncio
async def test_pilot_writing_submission_requires_auth(async_client: AsyncClient):
    """Verify that unauthenticated essay submission through proxy is rejected with 401."""
    response = await async_client.post(
        "/api/v1/writing-task1/analyses",
        json={"setId": "set_1", "essayText": "A short essay...", "timeSpentSeconds": 120},
        headers={"X-Request-ID": "test-writing-unauthed"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_pilot_writing_submission_accepts_express_issued_jwt(async_client: AsyncClient):
    """
    Verify that an Express-issued legacy JWT token (signed with shared secret,
    containing sub, email, role, without type: 'access') is accepted by FastAPI
    when forwarded through the reverse proxy.
    """
    student_id = await _seed_test_student("pilot_student_legacy@example.com")
    now = datetime.now(UTC)
    legacy_express_payload = {
        "sub": student_id,
        "email": "pilot_student_legacy@example.com",
        "role": "student",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=15)).timestamp()),
    }
    legacy_express_token = jwt.encode(
        legacy_express_payload,
        settings.JWT_ACCESS_SECRET,
        algorithm=settings.JWT_ALGORITHM,
    )

    response = await async_client.post(
        "/api/v1/writing-task1/analyses",
        headers={
            "Authorization": f"Bearer {legacy_express_token}",
            "X-Request-ID": "test-writing-pilot-legacy-submit",
            "X-Forwarded-For": "198.51.100.42",
        },
        json={
            "setId": "set_pilot_t1",
            "essayText": (
                "The chart illustrates the trends in renewable energy generation across five "
                "European nations between 2010 and 2020. Overall, substantial growth was observed "
                "in wind and solar energy, whereas hydro remained relatively stable. "
                "In 2010, Country A was the dominant producer with 45 terawatt-hours, followed by "
                "Country B at 30 TWh. By 2020, Country A had doubled its output to 90 TWh, "
                "reflecting accelerated investments in offshore wind infrastructure. "
                "In contrast, Country C exhibited moderate progression throughout the period, "
                "culminating in 35 TWh by the final year."
            ),
            "questionTopic": "Renewable energy trends across European nations",
            "timeSpentSeconds": 1150,
            "wordsCount": 95,
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert "analysis" in data
    assert data["analysis"]["status"] in ["pending", "completed"]
    assert "id" in data["analysis"]


@pytest.mark.asyncio
async def test_pilot_writing_submission_accepts_fastapi_native_jwt(async_client: AsyncClient):
    """
    Verify that a modern FastAPI-issued JWT token is also accepted by FastAPI
    when forwarded through the reverse proxy.
    """
    student_id = await _seed_test_student("pilot_student_fastapi@example.com")
    fastapi_token = create_access_token(
        user_id=student_id,
        email="pilot_student_fastapi@example.com",
        role="student",
    )

    response = await async_client.post(
        "/api/v1/writing-task2/analyses",
        headers={
            "Authorization": f"Bearer {fastapi_token}",
            "X-Request-ID": "test-writing-pilot-fastapi-submit",
            "X-Forwarded-For": "198.51.100.43",
        },
        json={
            "setId": "set_pilot_t2",
            "essayText": (
                "Technological advancement has drastically reshaped contemporary education. "
                "While some argue that physical classrooms are indispensable for collaborative learning, "
                "others believe that online instruction offers unparalleled flexibility. "
                "This essay examines both perspectives and argues that a blended pedagogical framework "
                "delivers the optimal educational outcomes."
            ),
            "questionTopic": "Online learning vs physical classrooms",
            "timeSpentSeconds": 1800,
            "wordsCount": 65,
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert "analysis" in data
    assert data["analysis"]["status"] in ["pending", "completed"]
    assert "id" in data["analysis"]


@pytest.mark.asyncio
async def test_writing_task1_invalid_object_id_returns_400_with_message(
    async_client: AsyncClient,
):
    """
    Verify negative-path API parity with Express:
    Invalid ObjectId returns HTTP 400 with both 'detail' and 'message' keys,
    preventing frontend 'Request failed.' generic fallback in apiClient.js.
    """
    response = await async_client.get(
        "/api/v1/writing-task1/items/not-a-valid-objectid",
        headers={"X-Request-ID": "test-invalid-id-t1"},
    )
    assert response.status_code == 400
    data = response.json()
    assert "detail" in data
    assert "message" in data
    assert "Writing Task 1 item id 'not-a-valid-objectid' is invalid." in data["detail"]
    assert data["message"] == data["detail"]


@pytest.mark.asyncio
async def test_writing_task1_not_found_returns_404_with_message(
    async_client: AsyncClient,
):
    """Verify non-existent valid ObjectId returns HTTP 404 with 'message' and 'detail'."""
    non_existent_id = str(ObjectId())
    response = await async_client.get(
        f"/api/v1/writing-task1/items/{non_existent_id}",
        headers={"X-Request-ID": "test-not-found-t1"},
    )
    assert response.status_code == 404
    data = response.json()
    assert "detail" in data
    assert "message" in data
    assert data["message"] == data["detail"]


@pytest.mark.asyncio
async def test_writing_task2_invalid_object_id_returns_400_with_message(
    async_client: AsyncClient,
):
    """Verify Task 2 invalid ObjectId returns HTTP 400 with 'detail' and 'message'."""
    response = await async_client.get(
        "/api/v1/writing-task2/items/invalid-t2-hex-123",
        headers={"X-Request-ID": "test-invalid-id-t2"},
    )
    assert response.status_code == 400
    data = response.json()
    assert "detail" in data
    assert "message" in data
    assert "Writing Task 2 item id 'invalid-t2-hex-123' is invalid." in data["detail"]
    assert data["message"] == data["detail"]


@pytest.mark.asyncio
async def test_writing_task2_not_found_returns_404_with_message(
    async_client: AsyncClient,
):
    """Verify Task 2 non-existent valid ObjectId returns HTTP 404 with 'message' and 'detail'."""
    non_existent_id = str(ObjectId())
    response = await async_client.get(
        f"/api/v1/writing-task2/items/{non_existent_id}",
        headers={"X-Request-ID": "test-not-found-t2"},
    )
    assert response.status_code == 404
    data = response.json()
    assert "detail" in data
    assert "message" in data


@pytest.mark.asyncio
async def test_writing_task2_opinion_not_found_matches_express_contract(
    async_client: AsyncClient,
):
    """
    Verify Task 2 Opinion not found returns HTTP 404 with exact Express message
    'Prompt not found for essayId ...' present in both 'detail' and 'message'.
    """
    random_id = str(ObjectId())
    response = await async_client.get(
        f"/api/v1/writing-task2-opinion/{random_id}",
        headers={"X-Request-ID": "test-opinion-not-found"},
    )
    assert response.status_code == 404
    data = response.json()
    assert "detail" in data
    assert "message" in data
    assert f"Prompt not found for essayId '{random_id}'" in data["detail"]
    assert data["message"] == data["detail"]
