from fastapi import APIRouter, Depends, Header, Query, status
from fastapi.responses import JSONResponse
from pymongo.asynchronous.database import AsyncDatabase

from app.core.dependencies import AuthenticatedUser, get_current_user, get_db, require_roles
from app.core.exceptions import PermissionDeniedException
from app.modules.assignments.application.additional_progression import AdditionalTaskProgression
from app.modules.assignments.application.classroom_homework import (
    ClassroomHomeworkOverviewResponse,
    ClassroomHomeworkResponse,
    GetClassroomHomework,
)
from app.modules.assignments.application.daily_completion import (
    CompleteDailyTask,
    DailyCompletionError,
    DailyCompletionRequest,
    DailyCompletionResponse,
)
from app.modules.assignments.application.daily_curriculum import GetDailyCurriculum
from app.modules.assignments.application.dtos import (
    CreateAssignmentCommand,
    RecentCompletedTasksDTO,
    TaskAttemptsDTO,
    UpdateAssignmentCommand,
)
from app.modules.assignments.application.submit_task_attempt import (
    SubmitTaskAttempt,
    SubmitTaskAttemptRequest,
    SubmitTaskAttemptResponse,
)
from app.modules.assignments.application.task_attempts import (
    ListRecentCompletedTasksUseCase,
    ListStudentTaskAttemptsUseCase,
)
from app.modules.assignments.application.unit_progress import (
    GetTeacherStudentProgress,
    TeacherStudentProgressResponse,
)
from app.modules.assignments.application.use_cases import (
    CreateAssignmentUseCase,
    ListClassAssignmentsUseCase,
    ListStudentAssignmentsUseCase,
    UpdateAssignmentUseCase,
)
from app.modules.assignments.infrastructure.repositories import (
    PyMongoAssignmentRepository,
    PyMongoDailyTaskUnitRepository,
    PyMongoStudentTaskAttemptRepository,
    PyMongoStudentUnitProgressRepository,
)
from app.modules.assignments.presentation.requests import (
    CreateAssignmentRequest,
    UpdateAssignmentRequest,
)
from app.modules.assignments.presentation.responses import (
    AssignmentDetailResponse,
    AssignmentListResponse,
)
from app.modules.classrooms.public import ClassroomNotFoundException, ClassroomService
from app.modules.enrollment.public import EnrollmentService, TeacherClassStudentAccess
from app.modules.examinations.public import ExaminationCatalogService
from app.modules.identity.public import IdentityService
from app.modules.writing.public import LegacyWritingAnalysisService, WritingCatalogService

teacher_assignments_router = APIRouter(
    prefix="/teacher/classes", tags=["Teacher Assignments & Homework"]
)
student_assignments_router = APIRouter(prefix="/students", tags=["Student Assignments & Homework"])


@student_assignments_router.get(
    "/me/task-attempts",
    response_model=TaskAttemptsDTO,
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Student role required"},
    },
)
async def list_my_task_attempts(
    page: str | None = None,
    limit: str | None = None,
    attempt_category: str | None = Query(None, alias="attemptCategory"),
    task_type: str | None = Query(None, alias="taskType"),
    task_ref_id: str | None = Query(None, alias="taskRefId"),
    source_type: str | None = Query(None, alias="sourceType"),
    current_user: AuthenticatedUser = Depends(require_roles("student")),
    db: AsyncDatabase = Depends(get_db),
) -> TaskAttemptsDTO:
    """List the authenticated student's legacy task attempts in reverse chronological order."""
    use_case = ListStudentTaskAttemptsUseCase(PyMongoStudentTaskAttemptRepository(db))
    return await use_case.execute(
        current_user.id,
        page=page,
        limit=limit,
        attempt_category=attempt_category,
        task_type=task_type,
        task_ref_id=task_ref_id,
        source_type=source_type,
    )


@student_assignments_router.get(
    "/me/daily-tasks/recent-completed",
    response_model=RecentCompletedTasksDTO,
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Student role required"},
    },
)
async def list_my_recent_completed_daily_tasks(
    limit: str | None = None,
    attempt_category: str | None = Query(None, alias="attemptCategory"),
    current_user: AuthenticatedUser = Depends(require_roles("student")),
    db: AsyncDatabase = Depends(get_db),
) -> RecentCompletedTasksDTO:
    """List completed legacy task attempts and links to their results."""
    use_case = ListRecentCompletedTasksUseCase(PyMongoStudentTaskAttemptRepository(db))
    return await use_case.execute(current_user.id, limit=limit, attempt_category=attempt_category)


@student_assignments_router.post(
    "/me/daily-tasks/attempts",
    status_code=status.HTTP_201_CREATED,
    response_model=SubmitTaskAttemptResponse,
    response_model_exclude_unset=True,
)
async def submit_my_task_attempt(
    payload: SubmitTaskAttemptRequest | None = None,
    idempotency_key: str | None = Header(None, alias="Idempotency-Key", max_length=200),
    current_user: AuthenticatedUser = Depends(require_roles("student")),
    db: AsyncDatabase = Depends(get_db),
) -> SubmitTaskAttemptResponse | JSONResponse:
    """Record an unlocked daily or additional task attempt."""
    student = await IdentityService(db).get_user_by_id(current_user.id)
    attempts = PyMongoStudentTaskAttemptRepository(db)
    examinations, writing = ExaminationCatalogService(db), WritingCatalogService(db)
    curriculum = GetDailyCurriculum(
        PyMongoDailyTaskUnitRepository(db), attempts, examinations, writing
    )
    use_case = SubmitTaskAttempt(
        curriculum,
        AdditionalTaskProgression(examinations, writing, attempts),
        attempts,
        PyMongoStudentUnitProgressRepository(db),
        LegacyWritingAnalysisService(db),
    )
    try:
        return await use_case.execute(
            payload or SubmitTaskAttemptRequest(),
            current_user.id,
            student.email if student else current_user.email,
            student.created_at if student else None,
            idempotency_key,
        )
    except DailyCompletionError as exc:
        return JSONResponse(status_code=exc.status_code, content={"message": str(exc)})


@student_assignments_router.post(
    "/me/daily-tasks/tasks/complete", response_model=DailyCompletionResponse
)
async def complete_my_daily_task(
    payload: DailyCompletionRequest | None = None,
    current_user: AuthenticatedUser = Depends(require_roles("student")),
    db: AsyncDatabase = Depends(get_db),
) -> DailyCompletionResponse | JSONResponse:
    """Record an idempotent completion for the current student's unlocked daily task."""
    student = await IdentityService(db).get_user_by_id(current_user.id)
    attempts = PyMongoStudentTaskAttemptRepository(db)
    curriculum = GetDailyCurriculum(
        PyMongoDailyTaskUnitRepository(db),
        attempts,
        ExaminationCatalogService(db),
        WritingCatalogService(db),
    )
    use_case = CompleteDailyTask(curriculum, attempts, PyMongoStudentUnitProgressRepository(db))
    try:
        return await use_case.execute(
            payload or DailyCompletionRequest(),
            current_user.id,
            student.email if student else current_user.email,
            student.created_at if student else None,
        )
    except DailyCompletionError as exc:
        return JSONResponse(status_code=exc.status_code, content={"message": str(exc)})


# ---------------- Teacher Assignment Endpoints ---------------- #


@teacher_assignments_router.get(
    "/{class_id}/students/{student_id}/progress",
    response_model=TeacherStudentProgressResponse,
    response_model_exclude_unset=True,
    responses={403: {"description": "Teacher access or active class membership required"}},
)
async def get_teacher_student_progress(
    class_id: str,
    student_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("teacher")),
    db: AsyncDatabase = Depends(get_db),
) -> TeacherStudentProgressResponse | JSONResponse:
    """List daily-unit progress for an active student in the teacher's classroom."""
    use_case = GetTeacherStudentProgress(
        TeacherClassStudentAccess(ClassroomService(db), EnrollmentService(db)),
        PyMongoStudentUnitProgressRepository(db),
    )
    try:
        return await use_case.execute(
            class_id, student_id, current_user.id, current_user.organization_id
        )
    except PermissionDeniedException as exc:
        return JSONResponse(status_code=exc.status_code, content={"message": exc.message})


@teacher_assignments_router.get(
    "/{class_id}/homework-units", response_model=ClassroomHomeworkOverviewResponse
)
async def get_teacher_class_homework_units(
    class_id: str,
    current_user: AuthenticatedUser = Depends(
        require_roles("teacher", "organization_admin", "platform_admin")
    ),
    db: AsyncDatabase = Depends(get_db),
):
    """Retrieve published homework and student completion in this classroom."""
    return await _classroom_homework(db, class_id, current_user)


@teacher_assignments_router.get(
    "/{class_id}/units/{unit_id}/homework", response_model=ClassroomHomeworkResponse
)
async def get_teacher_class_unit_homework(
    class_id: str,
    unit_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("teacher")),
    db: AsyncDatabase = Depends(get_db),
):
    """Retrieve homework activity for the selected published curriculum unit."""
    return await _classroom_homework(db, class_id, current_user, unit_id)


async def _classroom_homework(
    db: AsyncDatabase, class_id: str, user: AuthenticatedUser, unit_id: str | None = None
) -> ClassroomHomeworkResponse | JSONResponse:
    use_case = GetClassroomHomework(
        ClassroomService(db),
        EnrollmentService(db),
        IdentityService(db),
        PyMongoDailyTaskUnitRepository(db),
        PyMongoStudentUnitProgressRepository(db),
        PyMongoStudentTaskAttemptRepository(db),
        LegacyWritingAnalysisService(db),
    )
    try:
        return await use_case.execute(class_id, user.id, user.organization_id, unit_id)
    except ClassroomNotFoundException:
        return JSONResponse(status_code=404, content={"message": "Class not found."})


@teacher_assignments_router.get("/{class_id}/assignments", response_model=AssignmentListResponse)
async def list_teacher_class_assignments(
    class_id: str,
    current_user: AuthenticatedUser = Depends(
        require_roles("teacher", "organization_admin", "platform_admin")
    ),
    db: AsyncDatabase = Depends(get_db),
):
    """List published and draft assignments for a classroom."""
    assignment_repo = PyMongoAssignmentRepository(db)
    classroom_service = ClassroomService(db)
    use_case = ListClassAssignmentsUseCase(assignment_repo, classroom_service)
    assignments = await use_case.execute(classroom_id=class_id, teacher_id=current_user.id)
    return AssignmentListResponse(assignments=assignments)


@teacher_assignments_router.post(
    "/{class_id}/assignments",
    response_model=AssignmentDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_teacher_class_assignment(
    class_id: str,
    payload: CreateAssignmentRequest,
    current_user: AuthenticatedUser = Depends(
        require_roles("teacher", "organization_admin", "platform_admin")
    ),
    db: AsyncDatabase = Depends(get_db),
):
    """Create a new homework or practice assignment for a classroom."""
    assignment_repo = PyMongoAssignmentRepository(db)
    classroom_service = ClassroomService(db)
    use_case = CreateAssignmentUseCase(assignment_repo, classroom_service)
    cmd = CreateAssignmentCommand(
        classroom_id=class_id,
        teacher_id=current_user.id,
        organization_id=current_user.organization_id,
        title=payload.title,
        instructions=payload.instructions or "",
        assignment_type=payload.assignment_type or "general",
        content_ref_id=payload.content_ref_id,
        due_at=payload.due_at,
        status=payload.status or "published",
    )
    assignment = await use_case.execute(cmd)
    return AssignmentDetailResponse(assignment=assignment)


@teacher_assignments_router.patch(
    "/{class_id}/assignments/{assignment_id}",
    response_model=AssignmentDetailResponse,
)
async def update_teacher_class_assignment(
    class_id: str,
    assignment_id: str,
    payload: UpdateAssignmentRequest,
    current_user: AuthenticatedUser = Depends(
        require_roles("teacher", "organization_admin", "platform_admin")
    ),
    db: AsyncDatabase = Depends(get_db),
):
    """Update assignment deadline, instructions, or status."""
    assignment_repo = PyMongoAssignmentRepository(db)
    use_case = UpdateAssignmentUseCase(assignment_repo)
    cmd = UpdateAssignmentCommand(
        assignment_id=assignment_id,
        teacher_id=current_user.id,
        title=payload.title,
        instructions=payload.instructions,
        due_at=payload.due_at,
        status=payload.status,
    )
    updated = await use_case.execute(cmd)
    return AssignmentDetailResponse(assignment=updated)


# ---------------- Student Assignment Endpoints ---------------- #


@student_assignments_router.get("/me/assignments", response_model=AssignmentListResponse)
async def list_my_assignments(
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    """List active published assignments for the student's enrolled classroom."""
    assignment_repo = PyMongoAssignmentRepository(db)
    enrollment_service = EnrollmentService(db)
    use_case = ListStudentAssignmentsUseCase(assignment_repo, enrollment_service)
    assignments = await use_case.execute(student_id=current_user.id)
    return AssignmentListResponse(assignments=assignments)
