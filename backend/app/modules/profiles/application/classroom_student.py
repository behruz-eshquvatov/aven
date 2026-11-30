from app.core.exceptions import PermissionDeniedException
from app.modules.enrollment.public import EnrollmentService, TeacherClassStudentAccess
from app.modules.identity.public import IdentityService, UserDTO


async def find_student_for_teacher(
    identity: IdentityService,
    enrollment: EnrollmentService,
    access: TeacherClassStudentAccess,
    email: str,
    teacher_id: str,
    teacher_organization: str | None,
) -> UserDTO | None:
    student = await identity.get_active_student_by_email(email)
    if not student:
        return None
    classroom_id = await enrollment.get_student_active_class_id(student.id)
    if not classroom_id:
        return None

    try:
        classroom = await access.require_active_student(
            classroom_id,
            student.id,
            teacher_id,
            teacher_organization,
            allow_unassigned_teacher=True,
        )
    except PermissionDeniedException:
        return None

    organization_id = classroom.organization_id or teacher_organization
    if classroom.status != "active" or (
        organization_id and student.organization_id and student.organization_id != organization_id
    ):
        return None
    return student
