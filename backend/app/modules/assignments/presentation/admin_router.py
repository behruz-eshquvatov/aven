from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException, status
from pymongo.asynchronous.database import AsyncDatabase

from app.core.dependencies import get_db, require_persisted_platform_admin
from app.modules.assignments.application.admin_curriculum import (
    AdminCurriculumSources,
    AdminDailyUnits,
    list_admin_curriculum_sources,
    list_admin_daily_units,
)
from app.modules.assignments.infrastructure.repositories import PyMongoDailyTaskUnitRepository
from app.modules.examinations.public import ExaminationCatalogService
from app.modules.writing.public import WritingCatalogService

router = APIRouter(
    prefix="/admin/daily-units",
    tags=["Admin Curriculum"],
    dependencies=[Depends(require_persisted_platform_admin)],
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Platform administrator role required"},
    },
)


@router.get("", response_model=AdminDailyUnits)
async def get_admin_daily_units(db: AsyncDatabase = Depends(get_db)) -> AdminDailyUnits:
    """List every curriculum unit, including drafts, in curriculum order."""
    return await list_admin_daily_units(PyMongoDailyTaskUnitRepository(db))


@router.get("/sources", response_model=AdminCurriculumSources)
async def get_admin_daily_unit_sources(
    db: AsyncDatabase = Depends(get_db),
) -> AdminCurriculumSources:
    """List Reading, Listening, and Writing content available for curriculum authoring."""
    return await list_admin_curriculum_sources(
        ExaminationCatalogService(db), WritingCatalogService(db)
    )


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_admin_daily_unit(
    body: dict[str, Any] = Body(...),
    db: AsyncDatabase = Depends(get_db),
) -> dict[str, Any]:
    """Create a new curriculum daily task unit."""
    if not str(body.get("title") or "").strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unit title is required.",
        )
    created = await PyMongoDailyTaskUnitRepository(db).create_unit(body)
    return {"unit": {**created, "id": str(created["_id"])}}


@router.put("/{unit_id}", status_code=status.HTTP_200_OK)
async def update_admin_daily_unit(
    unit_id: str,
    body: dict[str, Any] = Body(...),
    db: AsyncDatabase = Depends(get_db),
) -> dict[str, Any]:
    """Update an existing curriculum daily task unit."""
    updated = await PyMongoDailyTaskUnitRepository(db).update_unit(unit_id, body)
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Daily unit '{unit_id}' not found.",
        )
    return {"unit": {**updated, "id": str(updated["_id"])}}


@router.delete("/{unit_id}", status_code=status.HTTP_200_OK)
async def delete_admin_daily_unit(
    unit_id: str,
    db: AsyncDatabase = Depends(get_db),
) -> dict[str, Any]:
    """Delete a curriculum daily task unit."""
    deleted = await PyMongoDailyTaskUnitRepository(db).delete_unit(unit_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Daily unit '{unit_id}' not found.",
        )
    return {"message": "Daily unit deleted.", "unitId": unit_id}
