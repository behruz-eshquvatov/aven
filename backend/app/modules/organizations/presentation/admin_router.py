from fastapi import APIRouter, Depends, Query, status
from pymongo.asynchronous.database import AsyncDatabase

from app.core.dependencies import get_db, require_persisted_platform_admin
from app.modules.organizations.application.dtos import (
    CreateOrganizationCommand,
    UpdateOrganizationCommand,
)
from app.modules.organizations.application.use_cases import (
    CreateOrganizationUseCase,
    DeleteOrganizationUseCase,
    UpdateOrganizationUseCase,
    _to_org_dto,
)
from app.modules.organizations.infrastructure.repositories import PyMongoOrganizationRepository
from app.modules.organizations.presentation.requests import (
    CreateOrganizationRequest,
    UpdateOrganizationRequest,
)
from app.modules.organizations.presentation.responses import OrganizationDetailResponse

router = APIRouter(
    prefix="/admin/organizations",
    tags=["Admin Organizations"],
    dependencies=[Depends(require_persisted_platform_admin)],
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Platform administrator role required"},
    },
)


@router.get("")
async def list_admin_organizations(
    q: str | None = Query(None, description="Search term"),
    status_filter: str = Query("all", alias="status", description="Status filter (default: all)"),
    db: AsyncDatabase = Depends(get_db),
):
    """List all organizations for platform admin (defaults to status='all')."""
    repo = PyMongoOrganizationRepository(db)
    orgs = await repo.list_all(status=status_filter.lower(), query=q)
    dtos = [_to_org_dto(o).model_dump(by_alias=True) for o in orgs]
    return {
        "collection": "organizations",
        "count": len(dtos),
        "organizations": dtos,
    }


@router.post("", response_model=OrganizationDetailResponse, status_code=status.HTTP_201_CREATED)
async def create_admin_organization(
    payload: CreateOrganizationRequest,
    db: AsyncDatabase = Depends(get_db),
):
    """Create a new organization (platform admin)."""
    created = await CreateOrganizationUseCase(PyMongoOrganizationRepository(db)).execute(
        CreateOrganizationCommand(
            name=payload.name,
            status=payload.status or "active",
            settings=payload.settings or {},
        )
    )
    return OrganizationDetailResponse(message="Organization created.", organization=created)


@router.put("/{organization_id}", response_model=OrganizationDetailResponse)
async def update_admin_organization(
    organization_id: str,
    payload: UpdateOrganizationRequest,
    db: AsyncDatabase = Depends(get_db),
):
    """Update an organization (platform admin)."""
    updated = await UpdateOrganizationUseCase(PyMongoOrganizationRepository(db)).execute(
        UpdateOrganizationCommand(
            organization_id=organization_id,
            name=payload.name,
            status=payload.status,
            settings=payload.settings,
        )
    )
    return OrganizationDetailResponse(message="Organization updated.", organization=updated)


@router.delete("/{organization_id}", status_code=status.HTTP_200_OK)
async def delete_admin_organization(
    organization_id: str,
    db: AsyncDatabase = Depends(get_db),
):
    """Delete an organization (platform admin)."""
    await DeleteOrganizationUseCase(PyMongoOrganizationRepository(db)).execute(organization_id)
    return {"message": "Organization deleted."}
