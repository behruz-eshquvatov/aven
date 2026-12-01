from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from pymongo.asynchronous.database import AsyncDatabase

from app.core.dependencies import AuthenticatedUser, get_current_user, get_db, require_roles
from app.core.exceptions import EntityNotFoundException, PermissionDeniedException
from app.modules.assignments.public import (
    AssignmentService,
    LegacyClassroomTaskAttemptDTO,
    ResultsCenterAttemptDetailDTO,
    TeacherLegacyAttemptFallback,
    TeacherLegacyAttemptRow,
)
from app.modules.classrooms.public import ClassroomService
from app.modules.enrollment.public import (
    EnrollmentService,
    TeacherClassStudentAccess,
    TeacherRoster,
)
from app.modules.examinations.application.dtos import (
    AttemptResultDTO,
    SaveAnswersCommand,
    StartAttemptCommand,
    SubmitAttemptCommand,
    TeacherAssignmentResultsDTO,
    TeacherAttemptSummaryDTO,
)
from app.modules.examinations.application.use_cases import (
    GetActiveAttemptUseCase,
    GetAttemptResultUseCase,
    GetAttemptUseCase,
    GetTeacherAssignmentResultsUseCase,
    GetTeacherAttemptDetailUseCase,
    GetTeacherStudentAttemptsUseCase,
    ListStudentAttemptsUseCase,
    SaveAnswersUseCase,
    StartExaminationAttemptUseCase,
    SubmitExaminationAttemptUseCase,
    map_attempt_to_result,
)
from app.modules.examinations.infrastructure.content_repository import (
    PyMongoContentRepository,
)
from app.modules.examinations.infrastructure.repositories import (
    PyMongoExaminationAttemptRepository,
)
from app.modules.examinations.presentation.audio import stream_audio_response
from app.modules.examinations.presentation.catalog_router import (
    legacy_listening_blocks_router,
    legacy_listening_router,
    legacy_reading_router,
)

__all__ = [
    "router",
    "legacy_teacher_router",
    "legacy_listening_router",
    "legacy_listening_blocks_router",
    "legacy_reading_router",
    "stream_audio_response",
]
from app.modules.examinations.presentation.requests import (
    SaveAnswersRequest,
    StartAttemptRequest,
    SubmitAttemptRequest,
)
from app.modules.examinations.presentation.responses import (
    AttemptDetailResponse,
    AttemptResultResponse,
    SaveAnswersResponse,
    StartAttemptResponse,
    StudentAttemptsListResponse,
    SubmitAttemptResponse,
)
from app.modules.examinations.public import ExaminationCatalogService
from app.modules.identity.public import IdentityService, StudentContact
from app.modules.study_activity.public import StudyActivityService
from app.modules.writing.public import LegacyWritingAnalysisService, WritingCatalogService

router = APIRouter(prefix="/examinations", tags=["Examinations"])


@router.post(
    "/attempts/start",
    response_model=StartAttemptResponse,
    status_code=status.HTTP_201_CREATED,
)
async def start_examination_attempt(
    body: StartAttemptRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    attempt_repo = PyMongoExaminationAttemptRepository(db)
    content_repo = PyMongoContentRepository(db)
    assignment_service = AssignmentService(db)
    enrollment_service = EnrollmentService(db)
    use_case = StartExaminationAttemptUseCase(
        attempt_repo=attempt_repo,
        content_repo=content_repo,
        assignment_service=assignment_service,
        enrollment_service=enrollment_service,
    )

    cmd = StartAttemptCommand(
        test_id=body.test_id,
        student_id=current_user.id,
        section=body.section,
        organization_id=current_user.organization_id,
        assignment_id=body.assignment_id,
        duration_seconds=body.duration_seconds,
    )
    attempt_dto = await use_case.execute(cmd)
    return StartAttemptResponse(attempt=attempt_dto)


@router.get(
    "/attempts/active",
    response_model=AttemptDetailResponse,
    status_code=status.HTTP_200_OK,
)
async def get_active_attempt(
    test_id: str = Query(..., alias="testId"),
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    attempt_repo = PyMongoExaminationAttemptRepository(db)
    use_case = GetActiveAttemptUseCase(attempt_repo)
    active = await use_case.execute(student_id=current_user.id, test_id=test_id)
    if not active:
        raise EntityNotFoundException("ActiveExaminationAttempt", test_id)
    return AttemptDetailResponse(attempt=active)


@router.get(
    "/attempts/{attempt_id}",
    response_model=AttemptDetailResponse,
    status_code=status.HTTP_200_OK,
)
async def get_examination_attempt(
    attempt_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    attempt_repo = PyMongoExaminationAttemptRepository(db)
    use_case = GetAttemptUseCase(attempt_repo)
    attempt_dto = await use_case.execute(attempt_id=attempt_id, student_id=current_user.id)
    return AttemptDetailResponse(attempt=attempt_dto)


@router.put(
    "/attempts/{attempt_id}/answers",
    response_model=SaveAnswersResponse,
    status_code=status.HTTP_200_OK,
)
async def save_answers(
    attempt_id: str,
    body: SaveAnswersRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    attempt_repo = PyMongoExaminationAttemptRepository(db)
    use_case = SaveAnswersUseCase(attempt_repo)

    cmd = SaveAnswersCommand(
        attempt_id=attempt_id,
        student_id=current_user.id,
        answers=body.answers,
    )
    updated = await use_case.execute(cmd)
    now = datetime.now(UTC)
    return SaveAnswersResponse(
        attemptId=updated.id,
        saved=True,
        remainingSeconds=updated.remaining_seconds,
        serverTime=now,
    )


@router.post(
    "/attempts/{attempt_id}/submit",
    response_model=SubmitAttemptResponse,
    status_code=status.HTTP_200_OK,
)
async def submit_examination_attempt(
    attempt_id: str,
    body: SubmitAttemptRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    attempt_repo = PyMongoExaminationAttemptRepository(db)
    study_activity = StudyActivityService(db)
    use_case = SubmitExaminationAttemptUseCase(attempt_repo, study_activity)

    cmd = SubmitAttemptCommand(
        attempt_id=attempt_id,
        student_id=current_user.id,
        submit_reason=body.submit_reason,
        final_answers=body.answers,
    )
    result_dto = await use_case.execute(cmd)
    return SubmitAttemptResponse(
        attempt=result_dto,
        evaluation=result_dto.evaluation,
    )


@router.get(
    "/attempts/{attempt_id}/result",
    response_model=AttemptResultResponse,
    status_code=status.HTTP_200_OK,
)
async def get_attempt_result(
    attempt_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    attempt_repo = PyMongoExaminationAttemptRepository(db)
    use_case = GetAttemptResultUseCase(attempt_repo)
    result_dto = await use_case.execute(attempt_id=attempt_id, student_id=current_user.id)
    return AttemptResultResponse(
        attempt=result_dto,
        evaluation=result_dto.evaluation,
    )


@router.get(
    "/students/me/history",
    response_model=StudentAttemptsListResponse,
    status_code=status.HTTP_200_OK,
)
async def list_student_history(
    limit: int = Query(default=50, ge=1, le=100),
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    attempt_repo = PyMongoExaminationAttemptRepository(db)
    use_case = ListStudentAttemptsUseCase(attempt_repo)
    results = await use_case.execute(student_id=current_user.id, limit=limit)
    return StudentAttemptsListResponse(count=len(results), attempts=results)


# ==============================================================================
# AUDIO STREAMING ENDPOINT
# ==============================================================================


@router.get("/audio/{audio_id}")
@router.head("/audio/{audio_id}")
async def stream_examination_audio(
    audio_id: str,
    request: Request,
    db: AsyncDatabase = Depends(get_db),
):
    return await stream_audio_response(audio_id, request, db)


# ==============================================================================
# TEACHER EXAMINATION REVIEW ENDPOINTS
# ==============================================================================


@router.get(
    "/teacher/classes/{class_id}/students/{student_id}/attempts",
    response_model=list[TeacherAttemptSummaryDTO],
    status_code=status.HTTP_200_OK,
)
async def get_teacher_class_student_attempts(
    class_id: str,
    student_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    attempt_repo = PyMongoExaminationAttemptRepository(db)
    classroom_service = ClassroomService(db)
    enrollment_service = EnrollmentService(db)
    use_case = GetTeacherStudentAttemptsUseCase(attempt_repo, classroom_service, enrollment_service)
    return await use_case.execute(
        teacher_id=current_user.id,
        student_id=student_id,
        class_id=class_id,
        user_roles=[current_user.role],
    )


@router.get(
    "/teacher/attempts/{attempt_id}",
    response_model=AttemptResultResponse,
    status_code=status.HTTP_200_OK,
)
async def get_teacher_attempt_detail(
    attempt_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    attempt_repo = PyMongoExaminationAttemptRepository(db)
    classroom_service = ClassroomService(db)
    enrollment_service = EnrollmentService(db)
    use_case = GetTeacherAttemptDetailUseCase(attempt_repo, classroom_service, enrollment_service)
    attempt_result = await use_case.execute(
        teacher_id=current_user.id,
        attempt_id=attempt_id,
        user_roles=[current_user.role],
    )
    return AttemptResultResponse(attempt=attempt_result, evaluation=attempt_result.evaluation)


@router.get(
    "/teacher/classes/{class_id}/assignments/{assignment_id}/results",
    response_model=TeacherAssignmentResultsDTO,
    status_code=status.HTTP_200_OK,
)
async def get_teacher_assignment_results(
    class_id: str,
    assignment_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    attempt_repo = PyMongoExaminationAttemptRepository(db)
    classroom_service = ClassroomService(db)
    assignment_service = AssignmentService(db)
    use_case = GetTeacherAssignmentResultsUseCase(
        attempt_repo, classroom_service, assignment_service
    )
    return await use_case.execute(
        teacher_id=current_user.id,
        class_id=class_id,
        assignment_id=assignment_id,
        user_roles=[current_user.role],
    )


# Legacy Teacher Routes Compatibility
legacy_teacher_router = APIRouter(prefix="/teacher", tags=["LegacyTeacher"])


class ClassroomStudentAttemptsResponse(BaseModel):
    student_id: str = Field(serialization_alias="studentId")
    count: int
    attempts: list[LegacyClassroomTaskAttemptDTO] | list[TeacherAttemptSummaryDTO]


@legacy_teacher_router.get(
    "/classes/{class_id}/students/{student_id}/attempts",
    response_model=ClassroomStudentAttemptsResponse,
    response_model_exclude_unset=True,
    responses={403: {"description": "Teacher access or active class membership required"}},
)
async def legacy_get_teacher_class_student_attempts(
    class_id: str,
    student_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("teacher")),
    db: AsyncDatabase = Depends(get_db),
) -> ClassroomStudentAttemptsResponse | JSONResponse:
    """List the classroom student's completed task attempts, with a native exam fallback."""
    classroom_service = ClassroomService(db)
    enrollment_service = EnrollmentService(db)
    access = TeacherClassStudentAccess(classroom_service, enrollment_service)
    try:
        await access.require_active_student(
            class_id,
            student_id,
            current_user.id,
            current_user.organization_id,
            allow_unassigned_teacher=True,
        )
    except PermissionDeniedException as exc:
        return JSONResponse(status_code=exc.status_code, content={"message": exc.message})

    legacy_attempts = await AssignmentService.list_classroom_task_attempts(db, student_id)
    if legacy_attempts:
        return ClassroomStudentAttemptsResponse(
            student_id=student_id, count=len(legacy_attempts), attempts=legacy_attempts
        )

    use_case = GetTeacherStudentAttemptsUseCase(
        PyMongoExaminationAttemptRepository(db), classroom_service, enrollment_service
    )
    native_attempts = await use_case.list_authorized_student_attempts(student_id)
    return ClassroomStudentAttemptsResponse(
        student_id=student_id, count=len(native_attempts), attempts=native_attempts
    )


class TeacherDirectoryAttemptsResponse(BaseModel):
    student_id: str = Field(serialization_alias="studentId")
    student_name: str = Field(serialization_alias="studentName")
    student_email: str = Field(serialization_alias="studentEmail")
    count: int
    attempts: list[TeacherLegacyAttemptRow] | list[TeacherAttemptSummaryDTO]


class TeacherNativeAttemptResponse(BaseModel):
    attempt: AttemptResultDTO


async def _teacher_directory_student(
    db: AsyncDatabase, user: AuthenticatedUser, student_id: str
) -> StudentContact | None:
    if not student_id.strip():
        return None
    roster = TeacherRoster(ClassroomService(db), EnrollmentService(db), IdentityService(db))
    students = await roster.list_students(user.id, user.organization_id, student_id=student_id)
    student = students.get(student_id)
    return student.contact if student else None


@legacy_teacher_router.get(
    "/students/{student_id}/attempts",
    response_model=TeacherDirectoryAttemptsResponse,
    response_model_exclude_unset=True,
)
async def legacy_get_teacher_student_attempts(
    student_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("teacher")),
    db: AsyncDatabase = Depends(get_db),
) -> TeacherDirectoryAttemptsResponse | JSONResponse:
    student = await _teacher_directory_student(db, current_user, student_id)
    if student is None:
        return JSONResponse(
            status_code=403, content={"message": "You do not have access to this student."}
        )
    history = AssignmentService.teacher_task_attempt_history(
        db,
        ExaminationCatalogService(db),
        WritingCatalogService(db),
        LegacyWritingAnalysisService(db),
    )
    attempts: (
        list[TeacherLegacyAttemptRow] | list[TeacherAttemptSummaryDTO]
    ) = await history.list_attempts(student.id)
    if not attempts:
        native = GetTeacherStudentAttemptsUseCase(
            PyMongoExaminationAttemptRepository(db), ClassroomService(db), EnrollmentService(db)
        )
        attempts = await native.list_authorized_student_attempts(student.id)
    return TeacherDirectoryAttemptsResponse(
        student_id=student.id,
        student_name=student.full_name,
        student_email=student.email,
        count=len(attempts),
        attempts=attempts,
    )


@legacy_teacher_router.get(
    "/students/{student_id}/attempts/{attempt_id}",
    response_model=ResultsCenterAttemptDetailDTO
    | TeacherLegacyAttemptFallback
    | TeacherNativeAttemptResponse,
    response_model_exclude_unset=True,
)
async def legacy_get_teacher_student_attempt_detail(
    student_id: str,
    attempt_id: str,
    current_user: AuthenticatedUser = Depends(require_roles("teacher")),
    db: AsyncDatabase = Depends(get_db),
) -> (
    ResultsCenterAttemptDetailDTO
    | TeacherLegacyAttemptFallback
    | TeacherNativeAttemptResponse
    | JSONResponse
):
    student = await _teacher_directory_student(db, current_user, student_id)
    if student is None:
        return JSONResponse(
            status_code=403, content={"message": "You do not have access to this student."}
        )
    history = AssignmentService.teacher_task_attempt_history(
        db,
        ExaminationCatalogService(db),
        WritingCatalogService(db),
        LegacyWritingAnalysisService(db),
    )
    detail = await history.get_attempt_detail(student.id, student.email, attempt_id)
    if detail is not None:
        return detail
    attempt = await PyMongoExaminationAttemptRepository(db).get_by_id_for_student(
        attempt_id, student.id
    )
    if attempt is None:
        return JSONResponse(status_code=404, content={"message": "Attempt not found."})
    return TeacherNativeAttemptResponse(attempt=map_attempt_to_result(attempt))
