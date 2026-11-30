from typing import Any

from fastapi import APIRouter, Body, Depends, Query
from fastapi.responses import JSONResponse
from pymongo.asynchronous.database import AsyncDatabase

from app.core.dependencies import AuthenticatedUser, get_current_user, get_db, require_roles
from app.modules.assignments.public import (
    AssignmentService,
    DailyCurriculumResponse,
    InvalidTaskResultQuery,
    RecentCompletedTasksDTO,
    ResultHistoryDTO,
    ResultsCenterAttemptDetailDTO,
    ResultsCenterDTO,
    ResultsCenterGroupAttemptsDTO,
    TaskResultDetailDTO,
    TaskResultNotFound,
    WritingResultRedirectDTO,
    recent_completed_category,
    recent_completed_limit,
)
from app.modules.classrooms.public import ClassroomService
from app.modules.enrollment.public import (
    EnrollmentService,
    TeacherClassStudentAccess,
    TeacherRoster,
)
from app.modules.examinations.public import ExaminationCatalogService
from app.modules.identity.public import IdentityService
from app.modules.profiles.application.classroom_student import find_student_for_teacher
from app.modules.profiles.application.dashboard_dtos import (
    RecentAttemptsWrapperDTO,
    StudentDashboardDTO,
)
from app.modules.profiles.application.dashboard_use_case import GetStudentDashboardUseCase
from app.modules.profiles.application.dtos import (
    SetPhoneExemptionCommand,
    UpdateStudentProfileCommand,
    UpdateTeacherProfileCommand,
)
from app.modules.profiles.application.use_cases import (
    GetStudentProfileUseCase,
    GetTeacherProfileUseCase,
    SetStudentPhoneExemptionUseCase,
    UpdateStudentProfileUseCase,
    UpdateTeacherProfileUseCase,
)
from app.modules.profiles.infrastructure.repositories import (
    PyMongoStudentProfileRepository,
    PyMongoTeacherProfileRepository,
)
from app.modules.profiles.presentation.requests import (
    LegacyPasswordUpdateRequest,
    RequestEmailChangeOtpRequest,
    SetPhoneExemptionRequest,
    UpdateStudentProfileRequest,
    UpdateTeacherProfileRequest,
    VerifyEmailChangeOtpRequest,
)
from app.modules.profiles.presentation.responses import (
    PhoneExemptionResponse,
    StudentProfileResponse,
    TeacherProfileResponse,
)
from app.modules.writing.public import LegacyWritingAnalysisService, WritingCatalogService

student_profiles_router = APIRouter(prefix="/students", tags=["Student Profiles"])
teacher_profiles_router = APIRouter(prefix="/teacher", tags=["Teacher Profiles"])


# ---------------- Student Profile Endpoints ---------------- #


@student_profiles_router.get("")
@student_profiles_router.get("/")
async def list_accessible_students(
    current_user: AuthenticatedUser = Depends(
        require_roles("teacher", "organization_admin", "platform_admin")
    ),
    db: AsyncDatabase = Depends(get_db),
):
    """List active students in the teacher's active classrooms."""
    roster = TeacherRoster(ClassroomService(db), EnrollmentService(db), IdentityService(db))
    students = await roster.list_students(current_user.id, current_user.organization_id)
    return {
        "students": [
            {
                "studentId": s.contact.email,
                "id": s.contact.id,
                "fullName": s.contact.full_name,
                "email": s.contact.email,
            }
            for s in students.values()
        ]
    }


@student_profiles_router.get("/me/profile", response_model=StudentProfileResponse)
async def get_my_student_profile(
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    """Retrieve the current student's learning profile."""
    repo = PyMongoStudentProfileRepository(db)
    use_case = GetStudentProfileUseCase(repo)
    profile_dto = await use_case.execute(
        student_id=current_user.email,
        email=current_user.email,
        full_name=None,
    )
    return StudentProfileResponse(profile=profile_dto)


@student_profiles_router.get("/me/dashboard", response_model=StudentDashboardDTO)
async def get_my_student_dashboard(
    current_user: AuthenticatedUser = Depends(require_roles("student")),
    db: AsyncDatabase = Depends(get_db),
):
    """Retrieve composite dashboard baseline for student."""
    use_case = GetStudentDashboardUseCase(db)
    return await use_case.execute(
        student_id=current_user.id,
        student_email=current_user.email,
    )


@student_profiles_router.get("/me/daily-tasks", response_model=DailyCurriculumResponse)
async def get_my_student_daily_tasks(
    status: str | None = None,
    current_user: AuthenticatedUser = Depends(require_roles("student")),
    db: AsyncDatabase = Depends(get_db),
):
    """Retrieve the current student's published curriculum and daily progress."""
    student = await IdentityService(db).get_user_by_id(current_user.id)
    return await AssignmentService.list_daily_curriculum(
        db,
        student_id=current_user.id,
        email=student.email if student else current_user.email,
        created_at=student.created_at if student else None,
        status_filter=status,
        examinations=ExaminationCatalogService(db),
        writing=WritingCatalogService(db),
    )


@student_profiles_router.get("/{student_id}/daily-tasks", response_model=DailyCurriculumResponse)
async def get_student_daily_tasks(
    student_id: str,
    status: str | None = None,
    current_user: AuthenticatedUser = Depends(require_roles("teacher", "student")),
    db: AsyncDatabase = Depends(get_db),
):
    """Retrieve daily progress by email for the student or their classroom teacher."""
    email = student_id.strip().lower()
    if current_user.role == "student":
        if email != current_user.email.strip().lower():
            return JSONResponse(
                status_code=403, content={"message": "You are not allowed to access this resource."}
            )
        return await get_my_student_daily_tasks(status, current_user, db)

    enrollment = EnrollmentService(db)
    student = await find_student_for_teacher(
        IdentityService(db),
        enrollment,
        TeacherClassStudentAccess(ClassroomService(db), enrollment),
        email,
        current_user.id,
        current_user.organization_id,
    )
    if not student:
        return JSONResponse(
            status_code=404, content={"message": f"Daily tasks not found for student '{email}'"}
        )
    return await AssignmentService.list_daily_curriculum(
        db,
        student_id=student.id,
        email=student.email,
        created_at=student.created_at,
        status_filter=status,
        examinations=ExaminationCatalogService(db),
        writing=WritingCatalogService(db),
    )


@student_profiles_router.get("/{student_id}/profile", response_model=StudentProfileResponse)
async def get_student_profile_by_id(
    student_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("teacher", "student")),
    db: AsyncDatabase = Depends(get_db),
):
    """Retrieve a student's profile (self or classroom teacher)."""
    normalized = student_id.strip().lower()
    if current_user.role == "student":
        if normalized not in (current_user.email.strip().lower(), current_user.id):
            return JSONResponse(
                status_code=403, content={"message": "You are not allowed to access this resource."}
            )
        profile_dto = await GetStudentProfileUseCase(PyMongoStudentProfileRepository(db)).execute(
            student_id=current_user.id
        )
        return StudentProfileResponse(profile=profile_dto)

    enrollment = EnrollmentService(db)
    student = await find_student_for_teacher(
        IdentityService(db),
        enrollment,
        TeacherClassStudentAccess(ClassroomService(db), enrollment),
        normalized,
        current_user.id,
        current_user.organization_id,
    )
    if not student:
        return JSONResponse(
            status_code=404, content={"message": f"Profile not found for '{normalized}'"}
        )
    profile_dto = await GetStudentProfileUseCase(PyMongoStudentProfileRepository(db)).execute(
        student_id=student.id
    )
    return StudentProfileResponse(profile=profile_dto)


@student_profiles_router.put("/{student_id}/profile", response_model=StudentProfileResponse)
async def update_student_profile_by_id(
    student_id: str,
    payload: UpdateStudentProfileRequest,
    current_user: AuthenticatedUser = Depends(
        require_roles("teacher", "organization_admin", "platform_admin")
    ),
    db: AsyncDatabase = Depends(get_db),
):
    """Teacher updates a classroom student's profile."""
    normalized = student_id.strip().lower()
    enrollment = EnrollmentService(db)
    student = await find_student_for_teacher(
        IdentityService(db),
        enrollment,
        TeacherClassStudentAccess(ClassroomService(db), enrollment),
        normalized,
        current_user.id,
        current_user.organization_id,
    )
    if not student:
        return JSONResponse(
            status_code=404, content={"message": f"Profile not found for '{normalized}'"}
        )
    updated_dto = await UpdateStudentProfileUseCase(PyMongoStudentProfileRepository(db)).execute(
        UpdateStudentProfileCommand(
            student_id=student.id,
            full_name=payload.full_name,
            bio=payload.bio,
            target_band=payload.target_band,
        )
    )
    return StudentProfileResponse(profile=updated_dto)


@student_profiles_router.put("/{student_id}/daily-tasks")
async def update_student_daily_tasks(
    student_id: str,
    body: dict[str, Any] = Body(...),
    current_user: AuthenticatedUser = Depends(
        require_roles("teacher", "organization_admin", "platform_admin")
    ),
    db: AsyncDatabase = Depends(get_db),
):
    """Teacher updates a classroom student's legacy daily-task units snapshot."""
    units = body.get("units")
    if not isinstance(units, list):
        return JSONResponse(
            status_code=400, content={"message": "Body must include `units` as an array."}
        )
    normalized = student_id.strip().lower()
    enrollment = EnrollmentService(db)
    student = await find_student_for_teacher(
        IdentityService(db),
        enrollment,
        TeacherClassStudentAccess(ClassroomService(db), enrollment),
        normalized,
        current_user.id,
        current_user.organization_id,
    )
    if not student:
        return JSONResponse(
            status_code=404, content={"message": f"Daily tasks not found for '{normalized}'"}
        )
    updated_units = await AssignmentService.update_student_daily_tasks(db, student.email, units)
    if updated_units is None:
        return JSONResponse(
            status_code=404, content={"message": f"Daily tasks not found for '{student.email}'"}
        )
    return {
        "message": "Daily tasks updated",
        "studentId": student.email,
        "units": updated_units,
    }


@student_profiles_router.patch(
    "/{student_id}/daily-tasks/units/{unit_id}/tasks/{task_id}/status"
)
async def update_student_daily_task_status(
    student_id: str,
    unit_id: str,
    task_id: str,
    body: dict[str, Any] = Body(...),
    current_user: AuthenticatedUser = Depends(
        require_roles("teacher", "organization_admin", "platform_admin")
    ),
    db: AsyncDatabase = Depends(get_db),
):
    """Teacher overrides the status of a task in a student's legacy daily-task snapshot."""
    next_status = body.get("status")
    if next_status not in ("pending", "in_progress", "completed", "locked"):
        return JSONResponse(
            status_code=400,
            content={"message": "Invalid status. Use one of: pending, in_progress, completed, locked"},
        )
    normalized = student_id.strip().lower()
    enrollment = EnrollmentService(db)
    student = await find_student_for_teacher(
        IdentityService(db),
        enrollment,
        TeacherClassStudentAccess(ClassroomService(db), enrollment),
        normalized,
        current_user.id,
        current_user.organization_id,
    )
    if not student:
        return JSONResponse(
            status_code=404, content={"message": f"Daily tasks not found for '{normalized}'"}
        )
    task, err = await AssignmentService.update_task_status(
        db, student.email, unit_id, task_id, next_status
    )
    if err:
        return JSONResponse(status_code=404, content={"message": err})
    return {
        "message": "Task status updated",
        "studentId": student.email,
        "unitId": unit_id,
        "task": task,
    }


@student_profiles_router.get(
    "/me/task-attempts/recent-completed",
    response_model=RecentCompletedTasksDTO | RecentAttemptsWrapperDTO,
)
async def get_my_recent_completed_attempts(
    limit: str | None = None,
    attempt_category: str | None = Query(None, alias="attemptCategory"),
    current_user: AuthenticatedUser = Depends(require_roles("student")),
    db: AsyncDatabase = Depends(get_db),
) -> RecentCompletedTasksDTO | RecentAttemptsWrapperDTO:
    """Retrieve legacy task completions, with a fallback for native exam records."""
    recent = await AssignmentService.list_student_recent_completions(
        db, current_user.id, limit, attempt_category
    )
    if recent.items or recent_completed_category(attempt_category):
        return recent
    use_case = GetStudentDashboardUseCase(db)
    dashboard = await use_case.execute(
        student_id=current_user.id,
        student_email=current_user.email,
    )
    items = dashboard.recent_attempts.items[: recent_completed_limit(limit)]
    return RecentAttemptsWrapperDTO(count=len(items), items=items)


@student_profiles_router.get(
    "/me/results",
    response_model=ResultsCenterDTO,
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Student role required"},
    },
)
async def list_my_result_groups(
    category: str | None = None,
    current_user: AuthenticatedUser = Depends(require_roles("student")),
    db: AsyncDatabase = Depends(get_db),
) -> ResultsCenterDTO:
    """Return the student's Results Center groups and available category counts."""
    return await AssignmentService.list_student_result_groups(
        db, current_user.id, category, ExaminationCatalogService(db), WritingCatalogService(db)
    )


@student_profiles_router.get(
    "/me/results/history",
    response_model=ResultHistoryDTO,
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Student role required"},
    },
)
async def get_my_task_result_history(
    category: str | None = None,
    current_user: AuthenticatedUser = Depends(require_roles("student")),
    db: AsyncDatabase = Depends(get_db),
) -> ResultHistoryDTO:
    """Group the student's completed legacy attempts and return previews of their latest results."""
    return await AssignmentService.get_student_result_history(
        db, current_user.id, category, ExaminationCatalogService(db), WritingCatalogService(db)
    )


@student_profiles_router.get(
    "/me/results/task-detail",
    response_model=TaskResultDetailDTO,
    responses={
        400: {"description": "Task type or reference is missing or invalid"},
        401: {"description": "Authentication required"},
        403: {"description": "Student role required"},
        404: {"description": "No completed attempts match the task or source"},
    },
)
async def get_my_task_result_detail(
    task_type: str | None = Query(None, alias="taskType"),
    task_ref_id: str | None = Query(None, alias="taskRefId"),
    source_type: str | None = Query(None, alias="sourceType"),
    attempt_number: str | None = Query(None, alias="attemptNumber"),
    current_user: AuthenticatedUser = Depends(require_roles("student")),
    db: AsyncDatabase = Depends(get_db),
) -> TaskResultDetailDTO | JSONResponse:
    """Return the student's selected completed attempt and other attempts for the same task."""
    try:
        return await AssignmentService.get_student_task_result(
            db,
            current_user.id,
            ExaminationCatalogService(db),
            WritingCatalogService(db),
            task_type=task_type,
            task_ref_id=task_ref_id,
            source_type=source_type,
            attempt_number=attempt_number,
        )
    except InvalidTaskResultQuery as exc:
        return JSONResponse(status_code=400, content={"message": str(exc)})
    except TaskResultNotFound as exc:
        return JSONResponse(status_code=404, content={"message": str(exc)})


@student_profiles_router.get(
    "/me/results/{task_group_id:path}/attempts",
    response_model=ResultsCenterGroupAttemptsDTO,
    responses={
        400: {"description": "Invalid task group ID"},
        401: {"description": "Authentication required"},
        403: {"description": "Student role required"},
        404: {"description": "No completed attempts match the task group"},
    },
)
async def list_my_result_group_attempts(
    task_group_id: str,
    sort: str | None = None,
    current_user: AuthenticatedUser = Depends(require_roles("student")),
    db: AsyncDatabase = Depends(get_db),
) -> ResultsCenterGroupAttemptsDTO | JSONResponse:
    """List the student's completed attempts in one Results Center group."""
    try:
        return await AssignmentService.list_student_result_group_attempts(
            db,
            current_user.id,
            task_group_id,
            sort,
            ExaminationCatalogService(db),
            WritingCatalogService(db),
        )
    except InvalidTaskResultQuery as exc:
        return JSONResponse(status_code=400, content={"message": str(exc)})
    except TaskResultNotFound as exc:
        return JSONResponse(status_code=404, content={"message": str(exc)})


@student_profiles_router.get(
    "/me/results/{task_group_id:path}/attempts/{attempt_ref}",
    response_model=ResultsCenterAttemptDetailDTO,
    responses={
        400: {"description": "Invalid task group ID"},
        401: {"description": "Authentication required"},
        403: {"description": "Student role required"},
        404: {"description": "No completed attempts match the task group"},
    },
)
async def get_my_result_group_attempt(
    task_group_id: str,
    attempt_ref: str,
    current_user: AuthenticatedUser = Depends(require_roles("student")),
    db: AsyncDatabase = Depends(get_db),
) -> ResultsCenterAttemptDetailDTO | JSONResponse:
    """Return a completed attempt and its feedback from an owned Results Center group."""
    try:
        return await AssignmentService.get_student_result_group_attempt(
            db,
            current_user.id,
            current_user.email,
            task_group_id,
            attempt_ref,
            ExaminationCatalogService(db),
            WritingCatalogService(db),
            LegacyWritingAnalysisService(db),
        )
    except InvalidTaskResultQuery as exc:
        return JSONResponse(status_code=400, content={"message": str(exc)})
    except TaskResultNotFound as exc:
        return JSONResponse(status_code=404, content={"message": str(exc)})


@student_profiles_router.get(
    "/me/results/{task_group_id:path}/writing-redirect",
    response_model=WritingResultRedirectDTO,
    responses={
        400: {"description": "Invalid or non-Writing task group"},
        401: {"description": "Authentication required"},
        403: {"description": "Student role required"},
        404: {"description": "No completed attempts match the task group"},
    },
)
async def get_my_writing_result_redirect(
    task_group_id: str,
    attempt_ref: str | None = Query(None, alias="attemptRef"),
    attempt_number: str | None = Query(None, alias="attemptNumber"),
    attempt_id: str | None = Query(None, alias="attemptId"),
    current_user: AuthenticatedUser = Depends(require_roles("student")),
    db: AsyncDatabase = Depends(get_db),
) -> WritingResultRedirectDTO | JSONResponse:
    """Resolve the frontend Writing analysis route for an owned result attempt."""
    try:
        return await AssignmentService.get_student_writing_redirect(
            db,
            current_user.id,
            task_group_id,
            attempt_ref or attempt_number or attempt_id or "",
            ExaminationCatalogService(db),
            WritingCatalogService(db),
        )
    except InvalidTaskResultQuery as exc:
        return JSONResponse(status_code=400, content={"message": str(exc)})
    except TaskResultNotFound as exc:
        return JSONResponse(status_code=404, content={"message": str(exc)})


@student_profiles_router.patch("/me/profile", response_model=StudentProfileResponse)
async def update_my_student_profile(
    payload: UpdateStudentProfileRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    """Update student bio, target band, or full name."""
    repo = PyMongoStudentProfileRepository(db)
    use_case = UpdateStudentProfileUseCase(repo)
    cmd = UpdateStudentProfileCommand(
        student_id=current_user.email,
        full_name=payload.full_name,
        bio=payload.bio,
        target_band=payload.target_band,
    )
    updated_dto = await use_case.execute(cmd)
    return StudentProfileResponse(profile=updated_dto)


@student_profiles_router.patch("/me/profile/password")
async def update_my_student_password(
    payload: LegacyPasswordUpdateRequest,
    current_user: AuthenticatedUser = Depends(require_roles("student")),
    db: AsyncDatabase = Depends(get_db),
):
    """Legacy student password update endpoint delegating to IdentityService."""
    confirm = payload.confirm_new_password or payload.confirm_password or ""
    await IdentityService(db).change_password(
        user_id=current_user.id,
        current_password=payload.current_password,
        new_password=payload.new_password,
        confirm_password=confirm,
    )
    return {"message": "Password updated successfully."}


@student_profiles_router.post("/me/profile/email/request-otp")
async def request_my_email_change_otp(
    payload: RequestEmailChangeOtpRequest,
    current_user: AuthenticatedUser = Depends(require_roles("student")),
    db: AsyncDatabase = Depends(get_db),
):
    """Request OTP to change the signed-in student's email address."""
    return await IdentityService(db).request_email_change_otp(
        user_id=current_user.id,
        current_password=payload.current_password,
        next_email=payload.next_email or payload.email or "",
    )


@student_profiles_router.post("/me/profile/email/verify-otp")
async def verify_my_email_change_otp(
    payload: VerifyEmailChangeOtpRequest,
    current_user: AuthenticatedUser = Depends(require_roles("student")),
    db: AsyncDatabase = Depends(get_db),
):
    """Verify OTP and update the signed-in student's email address."""
    updated_user = await IdentityService(db).verify_email_change_otp(
        user_id=current_user.id,
        next_email=payload.next_email or payload.email or "",
        code=payload.code,
    )
    return {
        "message": "Email updated successfully.",
        "email": updated_user.email,
        "user": updated_user.model_dump(by_alias=True),
    }


# ---------------- Teacher Profile Endpoints ---------------- #


@teacher_profiles_router.get("/me/profile", response_model=TeacherProfileResponse)
async def get_my_teacher_profile(
    current_user: AuthenticatedUser = Depends(
        require_roles("teacher", "organization_admin", "platform_admin")
    ),
    db: AsyncDatabase = Depends(get_db),
):
    """Retrieve current teacher's profile and specialization."""
    repo = PyMongoTeacherProfileRepository(db)
    use_case = GetTeacherProfileUseCase(repo)
    profile_dto = await use_case.execute(teacher_id=current_user.id)
    return TeacherProfileResponse(profile=profile_dto)


@teacher_profiles_router.patch("/me/profile", response_model=TeacherProfileResponse)
async def update_my_teacher_profile(
    payload: UpdateTeacherProfileRequest,
    current_user: AuthenticatedUser = Depends(
        require_roles("teacher", "organization_admin", "platform_admin")
    ),
    db: AsyncDatabase = Depends(get_db),
):
    """Update teacher bio, specialization, or display name."""
    repo = PyMongoTeacherProfileRepository(db)
    use_case = UpdateTeacherProfileUseCase(repo)
    cmd = UpdateTeacherProfileCommand(
        teacher_id=current_user.id,
        full_name=payload.full_name,
        bio=payload.bio,
        specialization=payload.specialization,
    )
    updated_dto = await use_case.execute(cmd)
    return TeacherProfileResponse(profile=updated_dto)


@teacher_profiles_router.patch(
    "/students/{student_id}/phone-exemption", response_model=PhoneExemptionResponse
)
async def set_student_phone_exemption(
    student_id: str,
    payload: SetPhoneExemptionRequest,
    current_user: AuthenticatedUser = Depends(
        require_roles("teacher", "organization_admin", "platform_admin")
    ),
    db: AsyncDatabase = Depends(get_db),
):
    """Grant or revoke temporary / permanent phone lock exemption for a student."""
    repo = PyMongoStudentProfileRepository(db)
    use_case = SetStudentPhoneExemptionUseCase(repo)
    cmd = SetPhoneExemptionCommand(
        student_id=student_id,
        teacher_id=current_user.id,
        mode=payload.mode,
    )
    updated_profile = await use_case.execute(cmd)
    return PhoneExemptionResponse(
        message="Phone exemption status updated.",
        phone_exemption=updated_profile.phone_exemption,
    )


@teacher_profiles_router.patch("/me/profile/password")
async def update_my_teacher_password(
    payload: LegacyPasswordUpdateRequest,
    current_user: AuthenticatedUser = Depends(
        require_roles("teacher", "organization_admin", "platform_admin")
    ),
    db: AsyncDatabase = Depends(get_db),
):
    """Legacy teacher password update endpoint delegating to IdentityService."""
    confirm = payload.confirm_new_password or payload.confirm_password or ""
    await IdentityService(db).change_password(
        user_id=current_user.id,
        current_password=payload.current_password,
        new_password=payload.new_password,
        confirm_password=confirm,
    )
    return {"message": "Password updated successfully."}
