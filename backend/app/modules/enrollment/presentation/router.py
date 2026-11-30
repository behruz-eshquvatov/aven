from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from pymongo.asynchronous.database import AsyncDatabase

from app.core.dependencies import AuthenticatedUser, get_current_user, get_db, require_roles
from app.modules.classrooms.public import ClassroomNotFoundException, ClassroomService
from app.modules.enrollment.application.class_student_search import (
    ClassStudentSearchResult,
    SearchClassStudents,
)
from app.modules.enrollment.application.use_cases import (
    InviteStudentToClassUseCase,
    LeaveClassUseCase,
    ListClassStudentsUseCase,
    ListStudentMembershipsUseCase,
    RemoveStudentFromClassUseCase,
    RespondToJoinRequestUseCase,
)
from app.modules.enrollment.infrastructure.repositories import PyMongoEnrollmentRepository
from app.modules.enrollment.presentation.requests import (
    InviteStudentRequest,
    LeaveClassRequest,
    RespondJoinRequest,
)
from app.modules.enrollment.presentation.responses import (
    ClassStudentsResponse,
    SimpleMessageResponse,
    StudentMembershipsResponse,
)
from app.modules.identity.public import IdentityService
from app.modules.organizations.public import OrganizationsService

teacher_enrollment_router = APIRouter(
    prefix="/teacher/classes", tags=["Teacher Classroom Enrollment"]
)
student_enrollment_router = APIRouter(prefix="/student", tags=["Student Classroom Enrollment"])


# ---------------- Teacher Classroom Enrollment Endpoints ---------------- #


@teacher_enrollment_router.get(
    "/{class_id}/students/search",
    response_model=ClassStudentSearchResult,
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Teacher role required"},
        404: {"description": "Class not found"},
    },
)
async def search_teacher_class_students(
    class_id: str,
    q: str = "",
    current_user: AuthenticatedUser = Depends(require_roles("teacher")),
    db: AsyncDatabase = Depends(get_db),
) -> ClassStudentSearchResult | JSONResponse:
    """Search active students within the classroom's organization and show invite availability."""
    use_case = SearchClassStudents(
        ClassroomService(db),
        IdentityService(db),
        PyMongoEnrollmentRepository(db),
        OrganizationsService(db),
    )
    try:
        return await use_case.execute(class_id, current_user.id, current_user.organization_id, q)
    except ClassroomNotFoundException:
        return JSONResponse(status_code=404, content={"message": "Class not found."})


@teacher_enrollment_router.get("/{class_id}/students", response_model=ClassStudentsResponse)
async def list_teacher_class_students(
    class_id: str,
    current_user: AuthenticatedUser = Depends(
        require_roles("teacher", "organization_admin", "platform_admin")
    ),
    db: AsyncDatabase = Depends(get_db),
):
    """List enrolled active students and pending join requests in a classroom."""
    classroom_service = ClassroomService(db)
    enrollment_repo = PyMongoEnrollmentRepository(db)

    classroom = await classroom_service.get_classroom_or_raise(class_id)
    students, pending = await ListClassStudentsUseCase(
        enrollment_repo=enrollment_repo,
        classroom_service=classroom_service,
        db=db,
    ).execute(class_id=class_id, teacher_id=current_user.id)

    return ClassStudentsResponse(
        classroom=classroom,
        students=students,
        pending_requests=pending,
    )


@teacher_enrollment_router.post("/{class_id}/students/invite", status_code=status.HTTP_201_CREATED)
@teacher_enrollment_router.post("/{class_id}/invite", status_code=status.HTTP_200_OK)
async def invite_student_to_class(
    class_id: str,
    payload: InviteStudentRequest,
    current_user: AuthenticatedUser = Depends(
        require_roles("teacher", "organization_admin", "platform_admin")
    ),
    db: AsyncDatabase = Depends(get_db),
):
    """Invite a student to join a classroom cohort."""
    if not payload.identifier:
        from app.core.exceptions import ValidationException

        raise ValidationException("Student identifier (studentId or email) is required.")

    classroom_service = ClassroomService(db)
    enrollment_repo = PyMongoEnrollmentRepository(db)

    use_case = InviteStudentToClassUseCase(
        enrollment_repo=enrollment_repo,
        classroom_service=classroom_service,
        db=db,
    )
    req = await use_case.execute(
        class_id=class_id,
        teacher_id=current_user.id,
        student_identifier=payload.identifier,
    )
    return {
        "message": "Invitation sent successfully.",
        "requestId": req.id,
        "studentId": req.student_id,
    }


@teacher_enrollment_router.delete(
    "/{class_id}/students/{student_id}", response_model=SimpleMessageResponse
)
async def remove_student_from_class(
    class_id: str,
    student_id: str,
    current_user: AuthenticatedUser = Depends(
        require_roles("teacher", "organization_admin", "platform_admin")
    ),
    db: AsyncDatabase = Depends(get_db),
):
    """Remove a student from a classroom roster."""
    classroom_service = ClassroomService(db)
    enrollment_repo = PyMongoEnrollmentRepository(db)

    use_case = RemoveStudentFromClassUseCase(
        enrollment_repo=enrollment_repo,
        classroom_service=classroom_service,
    )
    await use_case.execute(
        class_id=class_id,
        teacher_id=current_user.id,
        student_id=student_id,
    )
    return SimpleMessageResponse(message="Student removed from classroom.")


# ---------------- Student Enrollment Endpoints ---------------- #


@student_enrollment_router.get("/classes/memberships", response_model=StudentMembershipsResponse)
async def list_my_class_memberships(
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    """List classrooms in which the current student is enrolled."""
    classroom_service = ClassroomService(db)
    enrollment_repo = PyMongoEnrollmentRepository(db)

    use_case = ListStudentMembershipsUseCase(
        enrollment_repo=enrollment_repo,
        classroom_service=classroom_service,
        db=db,
    )
    mems = await use_case.execute(student_id=current_user.id)
    return StudentMembershipsResponse(memberships=mems)


@student_enrollment_router.post("/classes/{class_id}/leave", response_model=SimpleMessageResponse)
async def leave_my_class(
    class_id: str,
    payload: LeaveClassRequest = LeaveClassRequest(),
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    """Student voluntarily leaves an enrolled classroom."""
    enrollment_repo = PyMongoEnrollmentRepository(db)
    use_case = LeaveClassUseCase(enrollment_repo)
    await use_case.execute(class_id=class_id, student_id=current_user.id)
    return SimpleMessageResponse(message="You have left the classroom.")


@student_enrollment_router.post(
    "/class-join-requests/{request_id}/respond", response_model=SimpleMessageResponse
)
async def respond_to_join_request(
    request_id: str,
    payload: RespondJoinRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    """Student accepts or rejects a teacher's classroom join invitation."""
    enrollment_repo = PyMongoEnrollmentRepository(db)

    use_case = RespondToJoinRequestUseCase(
        enrollment_repo=enrollment_repo,
    )
    accepted = await use_case.execute(
        request_id=request_id,
        student_id=current_user.id,
        action=payload.action,
    )
    msg = "Class invitation accepted." if accepted else "Class invitation rejected."
    return SimpleMessageResponse(message=msg)
