from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, Query
from fastapi.responses import JSONResponse
from pymongo.asynchronous.database import AsyncDatabase

from app.core.dependencies import AuthenticatedUser, get_db, require_roles
from app.core.exceptions import PermissionDeniedException
from app.modules.analytics.application.classroom_snapshot import (
    GetTeacherStudentAnalytics,
    StudentNotFound,
    TeacherStudentAnalyticsResponse,
)
from app.modules.analytics.application.student_analytics import (
    GetStudentAnalytics,
    StudentAnalyticsResponse,
)
from app.modules.analytics.application.teacher_directory import (
    GetTeacherStudentDirectory,
    TeacherDirectoryQuery,
    TeacherDirectoryResponse,
)
from app.modules.analytics.infrastructure.repositories import PyMongoStudentAnalyticsRepository
from app.modules.assignments.public import StudentPerformanceService
from app.modules.classrooms.public import ClassroomService
from app.modules.enrollment.public import (
    EnrollmentService,
    TeacherClassStudentAccess,
    TeacherRoster,
)
from app.modules.identity.public import IdentityService
from app.modules.writing.public import LegacyWritingAnalysisService

router = APIRouter(prefix="/teacher", tags=["Teacher Student Analytics"])
student_router = APIRouter(prefix="/students", tags=["Student Analytics"])


@student_router.get("/me/analytics", response_model=StudentAnalyticsResponse)
async def get_my_student_analytics(
    period: str | None = None,
    legacy_range: str | None = Query(None, alias="range"),
    current_user: AuthenticatedUser = Depends(require_roles("student")),
    db: AsyncDatabase = Depends(get_db),
) -> StudentAnalyticsResponse:
    """Calculate study and performance analytics for the signed-in student."""
    use_case = GetStudentAnalytics(StudentPerformanceService(db), IdentityService(db))
    return await use_case.execute(current_user.id, period or legacy_range or "week")


@student_router.get("/{student_id}/analytics")
async def get_student_analytics_by_id(
    student_id: str,
    period: str | None = None,
    legacy_range: str | None = Query(None, alias="range"),
    current_user: AuthenticatedUser = Depends(require_roles("teacher", "student")),
    db: AsyncDatabase = Depends(get_db),
):
    """Retrieve analytics for a student (self or active classroom teacher)."""
    normalized = student_id.strip().lower()
    if current_user.role == "student":
        if normalized not in (current_user.email.strip().lower(), current_user.id):
            return JSONResponse(
                status_code=403, content={"message": "You are not allowed to access this resource."}
            )
        use_case = GetStudentAnalytics(StudentPerformanceService(db), IdentityService(db))
        return await use_case.execute(current_user.id, period or legacy_range or "week")

    roster = TeacherRoster(ClassroomService(db), EnrollmentService(db), IdentityService(db))
    students = await roster.list_students(current_user.id, current_user.organization_id)
    target = next(
        (
            s.contact
            for s in students.values()
            if s.contact.id == student_id.strip() or s.contact.email.strip().lower() == normalized
        ),
        None,
    )
    if not target:
        return JSONResponse(
            status_code=404, content={"message": f"Analytics not found for '{normalized}'"}
        )

    snapshot = await PyMongoStudentAnalyticsRepository(db).find_by_student_email(target.email)
    if snapshot:
        return snapshot.model_dump(by_alias=True)
    use_case = GetStudentAnalytics(StudentPerformanceService(db), IdentityService(db))
    return await use_case.execute(target.id, period or legacy_range or "week")


@student_router.put("/{student_id}/analytics")
async def update_student_analytics_by_id(
    student_id: str,
    body: dict[str, Any] = Body(...),
    current_user: AuthenticatedUser = Depends(
        require_roles("teacher", "organization_admin", "platform_admin")
    ),
    db: AsyncDatabase = Depends(get_db),
):
    """Teacher updates a classroom student's saved analytics snapshot."""
    ranges = body.get("ranges")
    if not isinstance(ranges, dict):
        return JSONResponse(status_code=400, content={"message": "Body must include `ranges`."})

    normalized = student_id.strip().lower()
    roster = TeacherRoster(ClassroomService(db), EnrollmentService(db), IdentityService(db))
    students = await roster.list_students(current_user.id, current_user.organization_id)
    target = next(
        (
            s.contact
            for s in students.values()
            if s.contact.id == student_id.strip() or s.contact.email.strip().lower() == normalized
        ),
        None,
    )
    if not target:
        return JSONResponse(
            status_code=404, content={"message": f"Analytics not found for '{normalized}'"}
        )

    updated = await PyMongoStudentAnalyticsRepository(db).upsert_by_student_email(
        target.email, ranges, body.get("heatmap")
    )
    if not updated:
        return JSONResponse(
            status_code=404, content={"message": f"Analytics not found for '{target.email}'"}
        )
    return {"message": "Analytics updated", "analytics": updated.model_dump(by_alias=True)}


@router.get("/students", response_model=TeacherDirectoryResponse)
async def get_teacher_student_directory(
    query: Annotated[TeacherDirectoryQuery, Query()],
    current_user: AuthenticatedUser = Depends(require_roles("teacher")),
    db: AsyncDatabase = Depends(get_db),
) -> TeacherDirectoryResponse:
    """List accessible students with class, performance, and weakness summaries."""
    use_case = GetTeacherStudentDirectory(
        TeacherRoster(ClassroomService(db), EnrollmentService(db), IdentityService(db)),
        StudentPerformanceService(db),
        LegacyWritingAnalysisService(db),
    )
    return await use_case.execute(current_user.id, current_user.organization_id, query)


@router.get(
    "/classes/{class_id}/students/{student_id}/analytics",
    response_model=TeacherStudentAnalyticsResponse,
    response_model_exclude_unset=True,
    responses={
        403: {"description": "Teacher access or active class membership required"},
        404: {"description": "Student record was not found"},
    },
)
async def get_teacher_student_analytics(
    class_id: str,
    student_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("teacher")),
    db: AsyncDatabase = Depends(get_db),
) -> TeacherStudentAnalyticsResponse | JSONResponse:
    """Return the active classroom student's saved analytics snapshot."""
    use_case = GetTeacherStudentAnalytics(
        TeacherClassStudentAccess(ClassroomService(db), EnrollmentService(db)),
        IdentityService(db),
        PyMongoStudentAnalyticsRepository(db),
    )
    try:
        return await use_case.execute(
            class_id, student_id, current_user.id, current_user.organization_id
        )
    except PermissionDeniedException as exc:
        return JSONResponse(status_code=exc.status_code, content={"message": exc.message})
    except StudentNotFound as exc:
        return JSONResponse(status_code=404, content={"message": str(exc)})
