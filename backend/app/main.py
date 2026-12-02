from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.error_handlers import register_exception_handlers
from app.core.logging import logger, setup_logging
from app.infrastructure.database import db_manager
from app.infrastructure.redis import redis_manager
from app.modules.analytics.presentation.router import router as classroom_analytics_router
from app.modules.analytics.presentation.router import student_router as student_analytics_router
from app.modules.assignments.presentation.admin_router import router as admin_curriculum_router
from app.modules.assignments.presentation.router import (
    student_assignments_router,
    teacher_assignments_router,
)
from app.modules.classrooms.presentation.router import router as classrooms_router
from app.modules.enrollment.presentation.router import (
    student_enrollment_router,
    teacher_enrollment_router,
)
from app.modules.examinations.presentation.admin_router import (
    router as admin_examinations_router,
)
from app.modules.examinations.presentation.phone_lock_ws import (
    router as phone_lock_ws_router,
)
from app.modules.examinations.presentation.router import (
    legacy_listening_blocks_router,
    legacy_listening_router,
    legacy_reading_router,
    legacy_teacher_router,
)
from app.modules.examinations.presentation.admin_router import (
    router as admin_examinations_router,
)
from app.modules.examinations.presentation.phone_lock_ws import (
    router as phone_lock_ws_router,
)
from app.modules.examinations.presentation.router import (
    router as examinations_router,
)
from app.modules.identity.presentation.router import router as identity_router
from app.modules.notifications.presentation.router import router as notifications_router
from app.modules.organizations.presentation.admin_router import (
    router as admin_organizations_router,
)
from app.modules.organizations.presentation.router import router as organizations_router
from app.modules.profiles.presentation.router import (
    student_profiles_router,
    teacher_profiles_router,
)
from app.modules.study_activity.presentation.router import study_activity_router
from app.modules.system.presentation.admin_router import router as admin_status_router
from app.modules.system.presentation.router import api_index_router
from app.modules.system.presentation.router import router as system_router
from app.modules.writing.infrastructure.worker_service import (
    WritingEvaluationWorkerService,
)
from app.modules.writing.presentation.admin_router import (
    router as admin_writing_router,
)
from app.modules.writing.presentation.router import (
    get_eval_provider,
    init_writing_module,
)
from app.modules.writing.presentation.admin_router import (
    router as admin_writing_router,
)
from app.modules.writing.presentation.router import (
    router as writing_router,
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan managing asynchronous database & cache pools."""
    setup_logging(level="DEBUG" if settings.DEBUG else "INFO")
    logger.info("Initializing IELTS Modular Monolith Backend...")

    # Connect to MongoDB using the official PyMongo Async API
    await db_manager.connect()

    # Initialize Writing module indexes, stale job reconciliation, and provider validation
    await init_writing_module(db_manager.get_database())

    # Start background Writing evaluation worker service
    writing_worker = WritingEvaluationWorkerService(
        db_manager.get_database(), eval_provider=get_eval_provider()
    )
    await writing_worker.start()

    # Connect to Redis
    await redis_manager.connect()

    logger.info("Backend services started successfully.")
    yield

    # Clean teardown
    logger.info("Shutting down backend services...")
    await writing_worker.stop()
    await redis_manager.disconnect()
    await db_manager.disconnect()
    logger.info("Teardown complete.")


app = FastAPI(
    title="IELTS Preparation and Performance Analysis Platform API",
    description=(
        "High-performance Modular Monolith backend powered by Python, "
        "FastAPI, Pydantic v2, and PyMongo Async."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Register centralized domain and validation error handlers
register_exception_handlers(app)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["Root"])
async def root():
    return {
        "message": "IELTS Platform API (FastAPI Modular Monolith)",
        "version": "1.0.0",
        "docs": "/docs",
        "api_v1": "/api/v1",
    }


# Mount API v1 Routers
app.include_router(api_index_router, prefix="/api/v1")
app.include_router(system_router, prefix="/api/v1")
app.include_router(admin_status_router, prefix="/api/v1")
app.include_router(admin_curriculum_router, prefix="/api/v1")
app.include_router(admin_examinations_router, prefix="/api/v1")
app.include_router(admin_writing_router, prefix="/api/v1")
app.include_router(admin_organizations_router, prefix="/api/v1")
app.include_router(phone_lock_ws_router)
app.include_router(identity_router, prefix="/api/v1")
app.include_router(organizations_router, prefix="/api/v1")
app.include_router(student_profiles_router, prefix="/api/v1")
app.include_router(teacher_profiles_router, prefix="/api/v1")
app.include_router(notifications_router, prefix="/api/v1")
app.include_router(classrooms_router, prefix="/api/v1")
app.include_router(teacher_enrollment_router, prefix="/api/v1")
app.include_router(student_enrollment_router, prefix="/api/v1")
app.include_router(teacher_assignments_router, prefix="/api/v1")
app.include_router(classroom_analytics_router, prefix="/api/v1")
app.include_router(student_analytics_router, prefix="/api/v1")
app.include_router(student_assignments_router, prefix="/api/v1")
app.include_router(study_activity_router, prefix="/api/v1")
app.include_router(examinations_router, prefix="/api/v1")
app.include_router(legacy_listening_router, prefix="/api/v1")
app.include_router(legacy_listening_blocks_router, prefix="/api/v1")
app.include_router(legacy_reading_router, prefix="/api/v1")
app.include_router(legacy_teacher_router, prefix="/api/v1")
app.include_router(writing_router, prefix="/api/v1")
