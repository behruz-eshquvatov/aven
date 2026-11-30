import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_root_endpoint(async_client: AsyncClient):
    response = await async_client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "IELTS Platform API" in data["message"]
    assert data["docs"] == "/docs"
    assert data["api_v1"] == "/api/v1"


@pytest.mark.asyncio
async def test_system_health_endpoint(async_client: AsyncClient):
    response = await async_client.get("/api/v1/system/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] in ["healthy", "degraded"]
    assert data["database_status"] == "connected"
    assert "timestamp" in data
    assert data["version"] == "1.0.0"


@pytest.mark.asyncio
async def test_system_info_endpoint(async_client: AsyncClient):
    response = await async_client.get("/api/v1/system/info")
    assert response.status_code == 200
    data = response.json()
    assert data["api_prefix"] == "/api/v1"
    assert "identity_access" in data["supported_modules"]
    assert "examination" in data["supported_modules"]
