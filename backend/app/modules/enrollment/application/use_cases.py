from pymongo.asynchronous.database import AsyncDatabase

from app.modules.classrooms.public import IClassroomService
from app.modules.enrollment.application.dtos import (
    ClassMembershipItemDTO,
    ClassPendingRequestDTO,
    ClassStudentItemDTO,
)
from app.modules.enrollment.application.interfaces import IEnrollmentRepository
from app.modules.enrollment.domain.entities import (
    ClassJoinRequest,
    ClassMembership,
    JoinRequestStatus,
    MembershipStatus,
)
from app.modules.enrollment.domain.exceptions import (
    DuplicateEnrollmentException,
    EnrollmentNotFoundException,
    JoinRequestNotFoundException,
)


class InviteStudentToClassUseCase:
    def __init__(
        self,
        enrollment_repo: IEnrollmentRepository,
        classroom_service: IClassroomService,
        db: AsyncDatabase,
    ):
        self.enrollment_repo = enrollment_repo
        self.classroom_service = classroom_service
        self.db = db

    async def execute(
        self, class_id: str, teacher_id: str, student_identifier: str
    ) -> ClassJoinRequest:
        classroom = await self.classroom_service.verify_teacher_access(class_id, teacher_id)

        # Find student by ID or email
        from bson import ObjectId

        query_filters = [{"email": student_identifier.lower().strip()}]
        try:
            query_filters.append({"_id": ObjectId(student_identifier)})
        except Exception:
            query_filters.append({"_id": student_identifier})

        student_user = await self.db["users"].find_one({"$or": query_filters})
        if not student_user:
            from app.core.exceptions import EntityNotFoundException

            raise EntityNotFoundException("Student", student_identifier)

        resolved_student_id = str(student_user["_id"])

        # Enforce tenant isolation if classroom is scoped to an organization
        if classroom.organization_id:
            from app.modules.enrollment.domain.exceptions import CrossTenantEnrollmentException

            student_org = str(
                student_user.get("organizationId") or student_user.get("organization_id") or ""
            )
            if student_org and student_org != str(classroom.organization_id):
                raise CrossTenantEnrollmentException(
                    "Student does not belong to the organization of this classroom."
                )

            # Also verify organization_memberships if present
            mem = await self.db["organization_memberships"].find_one(
                {
                    "user_id": {
                        "$in": [
                            resolved_student_id,
                            ObjectId(resolved_student_id)
                            if ObjectId.is_valid(resolved_student_id)
                            else resolved_student_id,
                        ]
                    }
                }
            )
            if mem:
                mem_org = str(mem.get("organization_id", ""))
                if mem_org and mem_org != str(classroom.organization_id):
                    raise CrossTenantEnrollmentException(
                        "Student does not belong to the organization of this classroom."
                    )

        # Prevent duplicate active enrollment across ANY class
        existing_active = await self.enrollment_repo.get_active_student_membership(
            resolved_student_id
        )
        if existing_active:
            raise DuplicateEnrollmentException(
                "This student is already in another group. A student can only be in one group."
            )

        # Check existing pending request
        pending = await self.enrollment_repo.get_pending_request(class_id, resolved_student_id)
        if pending:
            return pending

        req = ClassJoinRequest(
            id="",
            class_id=class_id,
            teacher_id=teacher_id,
            student_id=resolved_student_id,
            status=JoinRequestStatus.PENDING.value,
        )
        return await self.enrollment_repo.create_join_request(req)


class RespondToJoinRequestUseCase:
    def __init__(
        self,
        enrollment_repo: IEnrollmentRepository,
        classroom_service: IClassroomService | None = None,
    ):
        self.enrollment_repo = enrollment_repo

    async def execute(self, request_id: str, student_id: str, action: str) -> bool:
        req = await self.enrollment_repo.get_join_request_by_id(request_id)
        if not req or not req.is_pending():
            raise JoinRequestNotFoundException()

        if str(req.student_id) != str(student_id):
            from app.core.exceptions import PermissionDeniedException

            raise PermissionDeniedException("You cannot respond to another student's request.")

        if action.lower() == "accept":
            # Check duplicate active membership
            existing = await self.enrollment_repo.get_active_student_membership(student_id)
            if existing:
                raise DuplicateEnrollmentException("You are already enrolled in a group.")

            req.accept()
            await self.enrollment_repo.update_join_request(req)

            membership = ClassMembership(
                id="",
                class_id=req.class_id,
                teacher_id=req.teacher_id,
                student_id=student_id,
                status=MembershipStatus.ACTIVE.value,
            )
            await self.enrollment_repo.create_membership(membership)
            return True
        else:
            req.reject()
            await self.enrollment_repo.update_join_request(req)
            return False


class RemoveStudentFromClassUseCase:
    def __init__(
        self,
        enrollment_repo: IEnrollmentRepository,
        classroom_service: IClassroomService,
    ):
        self.enrollment_repo = enrollment_repo
        self.classroom_service = classroom_service

    async def execute(self, class_id: str, teacher_id: str, student_id: str) -> bool:
        await self.classroom_service.verify_teacher_access(class_id, teacher_id)

        membership = await self.enrollment_repo.get_membership(class_id, student_id)
        if not membership or not membership.is_active():
            raise EnrollmentNotFoundException()

        membership.mark_removed()
        await self.enrollment_repo.update_membership(membership)
        return True


class LeaveClassUseCase:
    def __init__(
        self,
        enrollment_repo: IEnrollmentRepository,
    ):
        self.enrollment_repo = enrollment_repo

    async def execute(self, class_id: str, student_id: str) -> bool:
        membership = await self.enrollment_repo.get_membership(class_id, student_id)
        if not membership or not membership.is_active():
            raise EnrollmentNotFoundException()

        membership.mark_left()
        await self.enrollment_repo.update_membership(membership)
        return True


class ListClassStudentsUseCase:
    def __init__(
        self,
        enrollment_repo: IEnrollmentRepository,
        classroom_service: IClassroomService,
        db: AsyncDatabase,
    ):
        self.enrollment_repo = enrollment_repo
        self.classroom_service = classroom_service
        self.db = db

    async def execute(
        self, class_id: str, teacher_id: str
    ) -> tuple[list[ClassStudentItemDTO], list[ClassPendingRequestDTO]]:
        await self.classroom_service.verify_teacher_access(class_id, teacher_id)

        memberships = await self.enrollment_repo.list_class_memberships(class_id, status="active")
        pending_requests = await self.enrollment_repo.list_pending_requests(class_id)

        # Bulk load user details
        all_student_ids = [m.student_id for m in memberships] + [
            r.student_id for r in pending_requests
        ]
        users = []
        if all_student_ids:
            cursor = self.db["users"].find(
                {"$or": [{"_id": {"$in": all_student_ids}}, {"email": {"$in": all_student_ids}}]}
            )
            users = await cursor.to_list(length=len(all_student_ids) * 2)

        user_by_key = {}
        for u in users:
            user_by_key[str(u.get("_id", ""))] = u
            user_by_key[str(u.get("email", "")).lower().strip()] = u

        student_dtos = []
        for m in memberships:
            u = user_by_key.get(str(m.student_id)) or user_by_key.get(
                str(m.student_id).lower().strip(), {}
            )
            student_dtos.append(
                ClassStudentItemDTO(
                    student_id=m.student_id,
                    full_name=u.get("fullName", "Student"),
                    email=u.get("email", ""),
                    status=m.status,
                    joined_at=m.joined_at,
                )
            )

        pending_dtos = []
        for r in pending_requests:
            u = user_by_key.get(str(r.student_id)) or user_by_key.get(
                str(r.student_id).lower().strip(), {}
            )
            pending_dtos.append(
                ClassPendingRequestDTO(
                    request_id=r.id,
                    student_id=r.student_id,
                    full_name=u.get("fullName"),
                    email=u.get("email"),
                    created_at=r.created_at,
                )
            )

        return student_dtos, pending_dtos


class ListStudentMembershipsUseCase:
    def __init__(
        self,
        enrollment_repo: IEnrollmentRepository,
        classroom_service: IClassroomService,
        db: AsyncDatabase,
    ):
        self.enrollment_repo = enrollment_repo
        self.classroom_service = classroom_service
        self.db = db

    async def execute(self, student_id: str) -> list[ClassMembershipItemDTO]:
        mems = await self.enrollment_repo.list_student_memberships(student_id, status="active")
        results = []
        for m in mems:
            c = await self.classroom_service.get_classroom(m.class_id)
            class_name = c.name if c else "Classroom"
            teacher_name = None
            if c:
                t_user = await self.db["users"].find_one(
                    {"$or": [{"_id": c.teacher_id}, {"email": c.teacher_id}]}
                )
                if t_user:
                    teacher_name = t_user.get("fullName")

            results.append(
                ClassMembershipItemDTO(
                    membership_id=m.id,
                    class_id=m.class_id,
                    class_name=class_name,
                    teacher_id=m.teacher_id,
                    teacher_name=teacher_name,
                    status=m.status,
                    joined_at=m.joined_at,
                )
            )
        return results
