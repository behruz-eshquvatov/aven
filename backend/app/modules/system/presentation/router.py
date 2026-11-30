from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import settings
from app.core.dependencies import get_db, get_redis_client
from app.infrastructure.redis import redis_manager
from app.modules.system.presentation.responses import HealthCheckResponse, SystemInfoResponse

router = APIRouter(prefix="/system", tags=["System & Health"])
api_index_router = APIRouter(tags=["System & Health"])


@api_index_router.get(
    "/",
    summary="API v1 discovery index",
    description="Returns API version, service name, and available modules.",
)
async def get_api_index() -> dict[str, object]:
    return {
        "version": "v1",
        "service": "IELTS Platform API",
        "modules": [
            "auth",
            "students",
            "analytics",
            "writing-task2-opinion",
            "writing-task2",
            "writing-task1",
            "listening-blocks",
            "listening-tests",
            "reading",
            "reading-admin",
            "system",
            "organizations",
        ],
        "authRoutes": {
            "register": "/api/v1/auth/register",
            "login": "/api/v1/auth/login",
            "forgotPassword": "POST /api/v1/auth/forgot-password",
            "verifyResetToken": "POST /api/v1/auth/reset-password/verify",
            "resetPassword": "POST /api/v1/auth/reset-password",
            "refresh": "POST /api/v1/auth/refresh",
            "logout": "POST /api/v1/auth/logout",
            "me": "GET /api/v1/auth/me",
        },
    }


@router.get(
    "/health",
    response_model=HealthCheckResponse,
    summary="Health check endpoint",
    description="Returns real-time status of FastAPI, MongoDB pool, and Redis connection.",
)
async def check_health(
    db: AsyncDatabase = Depends(get_db),
    redis=Depends(get_redis_client),
) -> HealthCheckResponse:
    # Check MongoDB ping
    try:
        await db.command("ping")
        db_status = "connected"
    except Exception as err:
        db_status = f"unhealthy: {err}"

    # Check Redis
    redis_status = "connected" if redis_manager.is_connected else "disconnected (degraded mode)"

    is_healthy = db_status == "connected"
    return HealthCheckResponse(
        status="healthy" if is_healthy else "degraded",
        timestamp=datetime.now(UTC),
        database_status=db_status,
        redis_status=redis_status,
        environment=settings.ENVIRONMENT,
        version="1.0.0",
    )


@router.get(
    "/info",
    response_model=SystemInfoResponse,
    summary="System information and capabilities",
)
async def get_system_info() -> SystemInfoResponse:
    return SystemInfoResponse()
