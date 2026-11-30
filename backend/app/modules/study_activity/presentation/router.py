from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Header, Query, status
from fastapi.responses import JSONResponse
from pymongo.asynchronous.database import AsyncDatabase

from app.core.dependencies import AuthenticatedUser, get_current_user, get_db, require_roles
from app.modules.classrooms.public import ClassroomService
from app.modules.enrollment.public import EnrollmentService, TeacherRoster
from app.modules.identity.public import IdentityService, StudentContact
from app.modules.study_activity.application.dtos import RecordStudyActivityCommand
from app.modules.study_activity.application.legacy_heatmap import (
    HeatmapDayRequest,
    HeatmapDayResponse,
    HeatmapUpdateError,
    LegacyHeatmapResponse,
    StudyActivityUpdateResponse,
    StudyTimeRequest,
    UpdateMyHeatmapDay,
    legacy_heatmap_response,
)
from app.modules.study_activity.application.use_cases import (
    GetStudentStudyHeatmapUseCase,
    RecordStudyActivityUseCase,
)
from app.modules.study_activity.domain.heatmap import heatmap_year, normalize_heatmap_entries
from app.modules.study_activity.infrastructure.repositories import PyMongoStudyActivityRepository
from app.modules.study_activity.presentation.requests import RecordStudyActivityRequest
from app.modules.study_activity.presentation.responses import (
    StudyActivityEventResponse,
    StudyHeatmapResponse,
)

study_activity_router = APIRouter(prefix="", tags=["Student Study Activity & Heatmap"])


@study_activity_router.post(
    "/students/me/study-activity/events",
    response_model=StudyActivityEventResponse,
    status_code=status.HTTP_201_CREATED,
)
async def record_study_activity_event(
    payload: RecordStudyActivityRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    """Record an educational learning event (reading, listening, etc.) for student."""
    repo = PyMongoStudyActivityRepository(db)
    use_case = RecordStudyActivityUseCase(repo)

    cmd = RecordStudyActivityCommand(
        student_id=current_user.id,
        organization_id=current_user.organization_id,
        event_type=payload.event_type,
        source_resource_type=payload.source_resource_type,
        source_resource_id=payload.source_resource_id,
        duration_minutes=payload.duration_minutes,
        metadata=payload.metadata,
        occurred_at=payload.occurred_at,
    )
    event_dto = await use_case.execute(cmd)
    return StudyActivityEventResponse(event=event_dto)


@study_activity_router.get(
    "/students/me/study-activity/heatmap",
    response_model=LegacyHeatmapResponse | StudyHeatmapResponse,
    response_model_exclude_unset=True,
)
async def get_student_study_heatmap(
    days_back: int | None = Query(None, alias="daysBack", ge=1, le=730),
    year: str | None = None,
    current_user: AuthenticatedUser = Depends(require_roles("student")),
    db: AsyncDatabase = Depends(get_db),
):
    """Retrieve a yearly student heatmap or a rolling window with daysBack."""
    return await _read_heatmap(
        db, current_user.id, year, days_back, student_email=current_user.email
    )


# ---------------- Backward Compatibility Legacy Endpoints ---------------- #


@study_activity_router.get(
    "/users/me/heatmap",
    response_model=LegacyHeatmapResponse | StudyHeatmapResponse,
    response_model_exclude_unset=True,
)
async def get_legacy_user_heatmap(
    days_back: int | None = Query(None, alias="daysBack", ge=1, le=730),
    year: str | None = None,
    current_user: AuthenticatedUser = Depends(require_roles("student", "teacher")),
    db: AsyncDatabase = Depends(get_db),
):
    """Retrieve the current user's calendar heatmap and cumulative activity."""
    return await _read_heatmap(db, current_user.id, year, days_back)


async def _read_heatmap(
    db: AsyncDatabase,
    user_id: str,
    year: str | None,
    days_back: int | None,
    *,
    student_email: str | None = None,
) -> LegacyHeatmapResponse | StudyHeatmapResponse | JSONResponse:
    today = datetime.now(UTC).date()
    calendar_year = heatmap_year(year, today.year)
    if calendar_year is None:
        return JSONResponse(
            status_code=400,
            content={"message": "Invalid `year`. Use a year between 1970 and 9999."},
        )
    use_case = GetStudentStudyHeatmapUseCase(PyMongoStudyActivityRepository(db))
    data = await use_case.execute(student_id=user_id, days_back=days_back or 365)
    native = StudyHeatmapResponse(
        heatmap=data.heatmap,
        total_minutes=data.total_minutes,
        active_days_count=data.active_days_count,
    )
    if days_back is not None and not year:
        return native
    snapshot = await IdentityService(db).get_study_heatmap_snapshot(user_id)
    if snapshot is None:
        return native
    return legacy_heatmap_response(
        normalize_heatmap_entries(snapshot.get("studyHeatmap")),
        calendar_year,
        today,
        data.total_minutes,
        data.active_days_count,
        student_id=student_email.strip().lower() if student_email is not None else None,
        user_id=None if student_email is not None else user_id,
    )


@study_activity_router.post("/users/me/heatmap/day", response_model=HeatmapDayResponse)
async def upsert_my_heatmap_day(
    payload: HeatmapDayRequest | None = None,
    current_user: AuthenticatedUser = Depends(require_roles("student", "teacher")),
    db: AsyncDatabase = Depends(get_db),
) -> HeatmapDayResponse | JSONResponse:
    """Keep the highest reported total for the user's selected study day."""
    use_case = UpdateMyHeatmapDay(IdentityService(db))
    try:
        return await use_case.execute(current_user.id, payload or HeatmapDayRequest())
    except HeatmapUpdateError as exc:
        return JSONResponse(status_code=exc.status_code, content={"message": str(exc)})


async def _activity_student(
    db: AsyncDatabase, actor: AuthenticatedUser, requested_email: str
) -> StudentContact:
    email = requested_email.strip().lower()
    if actor.role == "student" and email != actor.email.strip().lower():
        raise HeatmapUpdateError(403, "You are not allowed to access this resource.")
    identity = IdentityService(db)
    student = await identity.get_active_student_by_email(email)
    if actor.role == "student":
        if not student or student.id != actor.id:
            raise HeatmapUpdateError(404, f"Student not found for student '{email}'")
        return StudentContact(id=student.id, full_name=student.full_name, email=email)
    if student:
        roster = TeacherRoster(ClassroomService(db), EnrollmentService(db), identity)
        contacts = await roster.list_students(
            actor.id, actor.organization_id, student_id=student.id
        )
        if student.id in contacts:
            return contacts[student.id].contact
    raise HeatmapUpdateError(403, "You do not have access to this student.")


async def _write_activity(
    db: AsyncDatabase,
    actor: AuthenticatedUser,
    email: str,
    *,
    time: StudyTimeRequest | None = None,
    key: str | None = None,
) -> StudyActivityUpdateResponse | JSONResponse:
    try:
        student = await _activity_student(db, actor, email)
        writer = UpdateMyHeatmapDay(IdentityService(db))
        if time is None:
            return await writer.visit(student.id, student.email)
        return await writer.add_time(student.id, student.email, time, actor.id, key)
    except HeatmapUpdateError as exc:
        return JSONResponse(status_code=exc.status_code, content={"message": str(exc)})


@study_activity_router.post(
    "/students/me/study-activity/visit",
    response_model=StudyActivityUpdateResponse,
    response_model_exclude_unset=True,
)
async def mark_my_study_visit(
    user: AuthenticatedUser = Depends(require_roles("student")),
    db: AsyncDatabase = Depends(get_db),
) -> StudyActivityUpdateResponse | JSONResponse:
    return await _write_activity(db, user, user.email)


@study_activity_router.post(
    "/students/me/study-activity/task-time",
    response_model=StudyActivityUpdateResponse,
    response_model_exclude_unset=True,
)
async def add_my_study_time(
    payload: StudyTimeRequest | None = None,
    key: str | None = Header(None, alias="Idempotency-Key", max_length=200),
    user: AuthenticatedUser = Depends(require_roles("student")),
    db: AsyncDatabase = Depends(get_db),
) -> StudyActivityUpdateResponse | JSONResponse:
    return await _write_activity(db, user, user.email, time=payload or StudyTimeRequest(), key=key)


@study_activity_router.post(
    "/students/{student_email}/study-activity/visit",
    response_model=StudyActivityUpdateResponse,
    response_model_exclude_unset=True,
)
async def mark_student_study_visit(
    student_email: str,
    user: AuthenticatedUser = Depends(require_roles("student", "teacher")),
    db: AsyncDatabase = Depends(get_db),
) -> StudyActivityUpdateResponse | JSONResponse:
    return await _write_activity(db, user, student_email)


@study_activity_router.post(
    "/students/{student_email}/study-activity/task-time",
    response_model=StudyActivityUpdateResponse,
    response_model_exclude_unset=True,
)
async def add_student_study_time(
    student_email: str,
    payload: StudyTimeRequest | None = None,
    key: str | None = Header(None, alias="Idempotency-Key", max_length=200),
    user: AuthenticatedUser = Depends(require_roles("student", "teacher")),
    db: AsyncDatabase = Depends(get_db),
) -> StudyActivityUpdateResponse | JSONResponse:
    return await _write_activity(
        db, user, student_email, time=payload or StudyTimeRequest(), key=key
    )


@study_activity_router.get(
    "/students/{student_email}/study-activity/heatmap",
    response_model=LegacyHeatmapResponse | StudyHeatmapResponse,
    response_model_exclude_unset=True,
)
async def get_student_heatmap_by_email(
    student_email: str,
    year: str | None = None,
    user: AuthenticatedUser = Depends(require_roles("student", "teacher")),
    db: AsyncDatabase = Depends(get_db),
) -> LegacyHeatmapResponse | StudyHeatmapResponse | JSONResponse:
    try:
        student = await _activity_student(db, user, student_email)
    except HeatmapUpdateError as exc:
        return JSONResponse(status_code=exc.status_code, content={"message": str(exc)})
    return await _read_heatmap(db, student.id, year, None, student_email=student.email)
