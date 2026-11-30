from fastapi import APIRouter, Depends, status
from pymongo.asynchronous.database import AsyncDatabase

from app.core.dependencies import AuthenticatedUser, get_current_user, get_db, require_roles
from app.modules.classrooms.application.dtos import (
    CreateClassroomCommand,
    UpdateClassroomCommand,
)
from app.modules.classrooms.application.use_cases import (
    ArchiveClassroomUseCase,
    CreateClassroomUseCase,
    GetClassroomOverviewUseCase,
    GetClassroomUseCase,
    ListTeacherClassroomsUseCase,
    UpdateClassroomUseCase,
)
from app.modules.classrooms.infrastructure.repositories import PyMongoClassroomRepository
from app.modules.classrooms.presentation.requests import (
    CreateClassroomRequest,
    UpdateClassroomRequest,
)
from app.modules.classrooms.presentation.responses import (
    ClassroomDetailResponse,
    ClassroomListResponse,
    ClassroomOverviewResponse,
)

router = APIRouter(prefix="/teacher/classes", tags=["Classroom Management"])


@router.get("", response_model=ClassroomListResponse)
async def list_teacher_classes(
    current_user: AuthenticatedUser = Depends(
        require_roles("teacher", "organization_admin", "platform_admin")
    ),
    db: AsyncDatabase = Depends(get_db),
):
    """List classrooms owned by the authenticated teacher."""
    repo = PyMongoClassroomRepository(db)
    use_case = ListTeacherClassroomsUseCase(repo)
    classes = await use_case.execute(teacher_id=current_user.id)
    return ClassroomListResponse(classes=classes)


@router.post("", response_model=ClassroomDetailResponse, status_code=status.HTTP_201_CREATED)
async def create_teacher_class(
    payload: CreateClassroomRequest,
    current_user: AuthenticatedUser = Depends(
        require_roles("teacher", "organization_admin", "platform_admin")
    ),
    db: AsyncDatabase = Depends(get_db),
):
    """Create a new classroom cohort within the active organization."""
    repo = PyMongoClassroomRepository(db)
    use_case = CreateClassroomUseCase(repo)
    org_id = payload.organization_id or current_user.organization_id
    cmd = CreateClassroomCommand(
        teacher_id=current_user.id,
        organization_id=org_id,
        name=payload.name,
        description=payload.description or "",
        start_time=payload.start_time or "",
        status=payload.status or "active",
    )
    classroom = await use_case.execute(cmd)
    return ClassroomDetailResponse(classroom=classroom)


@router.get("/{class_id}", response_model=ClassroomDetailResponse)
async def get_teacher_class(
    class_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    """Retrieve classroom details."""
    repo = PyMongoClassroomRepository(db)
    use_case = GetClassroomUseCase(repo)
    classroom = await use_case.execute(classroom_id=class_id)
    return ClassroomDetailResponse(classroom=classroom)


@router.put("/{class_id}", response_model=ClassroomDetailResponse)
async def update_teacher_class(
    class_id: str,
    payload: UpdateClassroomRequest,
    current_user: AuthenticatedUser = Depends(
        require_roles("teacher", "organization_admin", "platform_admin")
    ),
    db: AsyncDatabase = Depends(get_db),
):
    """Update classroom information."""
    repo = PyMongoClassroomRepository(db)
    use_case = UpdateClassroomUseCase(repo)
    cmd = UpdateClassroomCommand(
        classroom_id=class_id,
        teacher_id=current_user.id,
        name=payload.name,
        description=payload.description,
        start_time=payload.start_time,
        status=payload.status,
        is_admin=(current_user.role in ("organization_admin", "platform_admin")),
    )
    updated = await use_case.execute(cmd)
    return ClassroomDetailResponse(classroom=updated)


@router.delete("/{class_id}", status_code=status.HTTP_200_OK)
async def delete_teacher_class(
    class_id: str,
    current_user: AuthenticatedUser = Depends(
        require_roles("teacher", "organization_admin", "platform_admin")
    ),
    db: AsyncDatabase = Depends(get_db),
):
    """Archive a classroom cohort."""
    repo = PyMongoClassroomRepository(db)
    use_case = ArchiveClassroomUseCase(repo)
    await use_case.execute(
        classroom_id=class_id,
        teacher_id=current_user.id,
        is_admin=(current_user.role in ("organization_admin", "platform_admin")),
    )
    return {"message": "Class deactivated."}


@router.get("/{class_id}/overview", response_model=ClassroomOverviewResponse)
async def get_teacher_class_overview(
    class_id: str,
    current_user: AuthenticatedUser = Depends(
        require_roles("teacher", "organization_admin", "platform_admin")
    ),
    db: AsyncDatabase = Depends(get_db),
):
    """Retrieve classroom overview with statistics."""
    repo = PyMongoClassroomRepository(db)
    use_case = GetClassroomOverviewUseCase(repo)
    overview = await use_case.execute(classroom_id=class_id)
    return ClassroomOverviewResponse(overview=overview)
