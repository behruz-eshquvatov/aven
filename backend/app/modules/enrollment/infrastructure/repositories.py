from datetime import UTC, datetime
from typing import Any

from bson import ObjectId
from pymongo.asynchronous.database import AsyncDatabase

from app.modules.enrollment.application.interfaces import IEnrollmentRepository
from app.modules.enrollment.domain.entities import (
    ClassJoinRequest,
    ClassMembership,
    JoinRequestStatus,
    MembershipStatus,
)


def _to_object_id_or_str(val: str) -> Any:
    try:
        return ObjectId(val)
    except Exception:
        return val


class PyMongoEnrollmentRepository(IEnrollmentRepository):
    def __init__(self, db: AsyncDatabase):
        self.memberships = db["class_memberships"]
        self.join_requests = db["class_join_requests"]

    def _membership_doc_to_entity(self, doc: dict[str, Any]) -> ClassMembership:
        return ClassMembership(
            id=str(doc.get("_id", "")),
            class_id=str(doc.get("classId", "")),
            teacher_id=str(doc.get("teacherId", "")),
            student_id=str(doc.get("studentId", "")),
            status=str(doc.get("status", MembershipStatus.ACTIVE.value)),
            joined_at=doc.get("joinedAt") or doc.get("createdAt") or datetime.now(UTC),
            removed_at=doc.get("removedAt"),
            created_at=doc.get("createdAt") or datetime.now(UTC),
            updated_at=doc.get("updatedAt") or datetime.now(UTC),
        )

    def _join_request_doc_to_entity(self, doc: dict[str, Any]) -> ClassJoinRequest:
        return ClassJoinRequest(
            id=str(doc.get("_id", "")),
            class_id=str(doc.get("classId", "")),
            teacher_id=str(doc.get("teacherId", "")),
            student_id=str(doc.get("studentId", "")),
            status=str(doc.get("status", JoinRequestStatus.PENDING.value)),
            responded_at=doc.get("respondedAt"),
            created_at=doc.get("createdAt") or datetime.now(UTC),
            updated_at=doc.get("updatedAt") or datetime.now(UTC),
        )

    async def create_membership(self, membership: ClassMembership) -> ClassMembership:
        cid = _to_object_id_or_str(membership.class_id)
        doc = {
            "classId": cid,
            "teacherId": membership.teacher_id,
            "studentId": membership.student_id,
            "status": membership.status,
            "joinedAt": membership.joined_at,
            "removedAt": membership.removed_at,
            "createdAt": membership.created_at,
            "updatedAt": membership.updated_at,
        }
        res = await self.memberships.insert_one(doc)
        membership.id = str(res.inserted_id)
        return membership

    async def get_membership(self, class_id: str, student_id: str) -> ClassMembership | None:
        cid = _to_object_id_or_str(class_id)
        sid = _to_object_id_or_str(student_id)
        doc = await self.memberships.find_one(
            {
                "$or": [{"classId": cid}, {"classId": str(class_id)}],
                "$and": [{"$or": [{"studentId": str(student_id)}, {"studentId": sid}]}],
            }
        )
        return self._membership_doc_to_entity(doc) if doc else None

    async def get_active_student_membership(self, student_id: str) -> ClassMembership | None:
        sid = _to_object_id_or_str(student_id)
        doc = await self.memberships.find_one(
            {
                "$or": [{"studentId": str(student_id)}, {"studentId": sid}],
                "status": MembershipStatus.ACTIVE.value,
            }
        )
        return self._membership_doc_to_entity(doc) if doc else None

    async def list_active_memberships_for_students(
        self, student_ids: list[str]
    ) -> list[ClassMembership]:
        ids = [*student_ids, *(_to_object_id_or_str(value) for value in student_ids)]
        cursor = self.memberships.find({"studentId": {"$in": ids}, "status": "active"}).sort(
            [("joinedAt", -1), ("_id", -1)]
        )
        return [self._membership_doc_to_entity(doc) async for doc in cursor]

    async def list_teacher_directory_memberships(
        self, teacher_id: str, class_id: str, *, student_id: str = ""
    ) -> list[tuple[str, str]]:
        teacher_ids = [teacher_id, _to_object_id_or_str(teacher_id)]
        if student_id:
            # Some native enrollments store the teacher only on the classroom.
            teacher_ids.extend([None, ""])
        query: dict[str, Any] = {
            "teacherId": {"$in": teacher_ids},
            "status": "active",
        }
        if class_id:
            query["classId"] = {"$in": [class_id, _to_object_id_or_str(class_id)]}
        if student_id:
            query["studentId"] = {"$in": [student_id, _to_object_id_or_str(student_id)]}
        cursor = self.memberships.find(query, {"classId": 1, "studentId": 1})
        return [
            (str(row["classId"]), str(row["studentId"]).strip())
            async for row in cursor
            if row.get("classId") and row.get("studentId")
        ]

    async def list_pending_requests_for_students(
        self, class_id: str, student_ids: list[str]
    ) -> list[ClassJoinRequest]:
        ids = [*student_ids, *(_to_object_id_or_str(value) for value in student_ids)]
        cursor = self.join_requests.find(
            {
                "classId": {"$in": [class_id, _to_object_id_or_str(class_id)]},
                "studentId": {"$in": ids},
                "status": "pending",
            }
        ).sort([("createdAt", 1), ("_id", 1)])
        return [self._join_request_doc_to_entity(doc) async for doc in cursor]

    async def list_active_class_student_ids(
        self, class_id: str, teacher_id: str, *, allow_unassigned_teacher: bool = False
    ) -> list[str]:
        teacher_ids = [teacher_id, _to_object_id_or_str(teacher_id)]
        if allow_unassigned_teacher:
            teacher_ids.extend([None, ""])
        ids = await self.memberships.distinct(
            "studentId",
            {
                "classId": {"$in": [class_id, _to_object_id_or_str(class_id)]},
                "teacherId": {"$in": teacher_ids},
                "status": "active",
            },
        )
        return list(
            dict.fromkeys(
                student_id for value in ids if value and (student_id := str(value).strip())
            )
        )

    async def has_active_membership_for_teacher(
        self,
        class_id: str,
        teacher_id: str,
        student_id: str,
        *,
        allow_unassigned_teacher: bool = False,
    ) -> bool:
        teacher_ids = [teacher_id, _to_object_id_or_str(teacher_id)]
        if allow_unassigned_teacher:
            teacher_ids.extend([None, ""])
        membership = await self.memberships.find_one(
            {
                "classId": {"$in": [class_id, _to_object_id_or_str(class_id)]},
                "teacherId": {"$in": teacher_ids},
                "studentId": {"$in": [student_id, _to_object_id_or_str(student_id)]},
                "status": MembershipStatus.ACTIVE.value,
            },
            {"_id": 1},
        )
        return membership is not None

    async def list_class_memberships(
        self, class_id: str, status: str | None = "active"
    ) -> list[ClassMembership]:
        cid = _to_object_id_or_str(class_id)
        query: dict[str, Any] = {"$or": [{"classId": cid}, {"classId": str(class_id)}]}
        if status:
            query["status"] = status
        cursor = self.memberships.find(query).sort("joinedAt", -1)
        docs = await cursor.to_list(length=500)
        return [self._membership_doc_to_entity(d) for d in docs]

    async def list_student_memberships(
        self, student_id: str, status: str | None = "active"
    ) -> list[ClassMembership]:
        sid = _to_object_id_or_str(student_id)
        query: dict[str, Any] = {"$or": [{"studentId": str(student_id)}, {"studentId": sid}]}
        if status:
            query["status"] = status
        cursor = self.memberships.find(query).sort("joinedAt", -1)
        docs = await cursor.to_list(length=100)
        return [self._membership_doc_to_entity(d) for d in docs]

    async def update_membership(self, membership: ClassMembership) -> ClassMembership:
        mid = _to_object_id_or_str(membership.id)
        doc = {
            "status": membership.status,
            "removedAt": membership.removed_at,
            "updatedAt": datetime.now(UTC),
        }
        await self.memberships.update_one({"_id": mid}, {"$set": doc})
        return membership

    async def create_join_request(self, join_request: ClassJoinRequest) -> ClassJoinRequest:
        cid = _to_object_id_or_str(join_request.class_id)
        doc = {
            "classId": cid,
            "teacherId": join_request.teacher_id,
            "studentId": join_request.student_id,
            "status": join_request.status,
            "respondedAt": join_request.responded_at,
            "createdAt": join_request.created_at,
            "updatedAt": join_request.updated_at,
        }
        res = await self.join_requests.insert_one(doc)
        join_request.id = str(res.inserted_id)
        return join_request

    async def get_join_request_by_id(self, request_id: str) -> ClassJoinRequest | None:
        rid = _to_object_id_or_str(request_id)
        doc = await self.join_requests.find_one({"_id": rid})
        return self._join_request_doc_to_entity(doc) if doc else None

    async def get_pending_request(self, class_id: str, student_id: str) -> ClassJoinRequest | None:
        cid = _to_object_id_or_str(class_id)
        sid = _to_object_id_or_str(student_id)
        doc = await self.join_requests.find_one(
            {
                "$or": [{"classId": cid}, {"classId": str(class_id)}],
                "$and": [{"$or": [{"studentId": str(student_id)}, {"studentId": sid}]}],
                "status": JoinRequestStatus.PENDING.value,
            }
        )
        return self._join_request_doc_to_entity(doc) if doc else None

    async def list_pending_requests(self, class_id: str) -> list[ClassJoinRequest]:
        cid = _to_object_id_or_str(class_id)
        cursor = self.join_requests.find(
            {
                "$or": [{"classId": cid}, {"classId": str(class_id)}],
                "status": JoinRequestStatus.PENDING.value,
            }
        ).sort("createdAt", -1)
        docs = await cursor.to_list(length=200)
        return [self._join_request_doc_to_entity(d) for d in docs]

    async def update_join_request(self, join_request: ClassJoinRequest) -> ClassJoinRequest:
        rid = _to_object_id_or_str(join_request.id)
        doc = {
            "status": join_request.status,
            "respondedAt": join_request.responded_at,
            "updatedAt": datetime.now(UTC),
        }
        await self.join_requests.update_one({"_id": rid}, {"$set": doc})
        return join_request
