from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.dependencies import require_persisted_platform_admin

router = APIRouter(
    prefix="/admin",
    tags=["Platform Administration"],
    dependencies=[Depends(require_persisted_platform_admin)],
)


class AdminSection(BaseModel):
    key: str
    label: str
    path: str


class AdminStatus(BaseModel):
    message: str
    sections: list[AdminSection]


@router.get(
    "/status",
    response_model=AdminStatus,
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Platform administrator role required"},
    },
)
async def get_admin_status() -> AdminStatus:
    """Confirm administrator access and list the available administration APIs."""
    return AdminStatus(
        message="Super admin access granted.",
        sections=[
            AdminSection(key="daily-units", label="Daily Units", path="/api/v1/admin/daily-units")
        ],
    )
