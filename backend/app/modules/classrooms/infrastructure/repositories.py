from datetime import UTC, datetime
from typing import Any

from bson import ObjectId
from pymongo.asynchronous.database import AsyncDatabase

from app.modules.classrooms.application.interfaces import IClassroomRepository
from app.modules.classrooms.domain.entities import Classroom, ClassroomStatus


def _to_object_id_or_str(val: str) -> Any:
    try:
        return ObjectId(val)
    except Exception:
        return val


class PyMongoClassroomRepository(IClassroomRepository):
    def __init__(self, db: AsyncDatabase):
        self.collection = db["classes"]
        self.memberships = db["class_memberships"]
        self.join_requests = db["class_join_requests"]

    def _doc_to_entity(self, doc: dict[str, Any]) -> Classroom:
        return Classroom(
            id=str(doc.get("_id", "")),
            name=str(doc.get("name", "")),
            teacher_id=str(doc.get("teacherId", "")),
            organization_id=str(doc.get("organizationId")) if doc.get("organizationId") else None,
            description=str(doc.get("description", "")),
            start_time=str(doc.get("startTime", "")),
            status=str(doc.get("status", ClassroomStatus.ACTIVE.value)),
            created_at=doc.get("createdAt") or datetime.now(UTC),
            updated_at=doc.get("updatedAt") or datetime.now(UTC),
        )

    async def create(self, classroom: Classroom) -> Classroom:
        doc = {
            "name": classroom.name,
            "teacherId": classroom.teacher_id,
            "organizationId": _to_object_id_or_str(classroom.organization_id)
            if classroom.organization_id
            else None,
            "description": classroom.description,
            "startTime": classroom.start_time,
            "status": classroom.status,
            "createdAt": classroom.created_at,
            "updatedAt": classroom.updated_at,
        }
        res = await self.collection.insert_one(doc)
        classroom.id = str(res.inserted_id)
        return classroom

    async def get_by_id(self, classroom_id: str) -> Classroom | None:
        query_id = _to_object_id_or_str(classroom_id)
        doc = await self.collection.find_one({"_id": query_id})
        return self._doc_to_entity(doc) if doc else None

    async def list_active_by_ids(self, classroom_ids: set[str]) -> list[Classroom]:
        ids = [*classroom_ids, *(_to_object_id_or_str(value) for value in classroom_ids)]
        cursor = self.collection.find({"_id": {"$in": ids}, "status": "active"})
        return [self._doc_to_entity(doc) async for doc in cursor]

    async def list_by_teacher(self, teacher_id: str) -> list[Classroom]:
        cursor = self.collection.find({"teacherId": str(teacher_id)}).sort("updatedAt", -1)
        docs = await cursor.to_list(length=100)
        return [self._doc_to_entity(d) for d in docs]

    async def list_by_organization(
        self, organization_id: str, status: str | None = None
    ) -> list[Classroom]:
        oid = _to_object_id_or_str(organization_id)
        filter_dict: dict[str, Any] = {
            "$or": [{"organizationId": oid}, {"organizationId": str(organization_id)}]
        }
        if status:
            filter_dict["status"] = status
        cursor = self.collection.find(filter_dict).sort("updatedAt", -1)
        docs = await cursor.to_list(length=200)
        return [self._doc_to_entity(d) for d in docs]

    async def update(self, classroom: Classroom) -> Classroom:
        query_id = _to_object_id_or_str(classroom.id)
        doc = {
            "name": classroom.name,
            "teacherId": classroom.teacher_id,
            "organizationId": _to_object_id_or_str(classroom.organization_id)
            if classroom.organization_id
            else None,
            "description": classroom.description,
            "startTime": classroom.start_time,
            "status": classroom.status,
            "updatedAt": datetime.now(UTC),
        }
        await self.collection.update_one({"_id": query_id}, {"$set": doc})
        return classroom

    async def count_active_members(self, classroom_id: str) -> int:
        cid = _to_object_id_or_str(classroom_id)
        return await self.memberships.count_documents(
            {"$or": [{"classId": cid}, {"classId": str(classroom_id)}], "status": "active"}
        )

    async def count_pending_requests(self, classroom_id: str) -> int:
        cid = _to_object_id_or_str(classroom_id)
        return await self.join_requests.count_documents(
            {"$or": [{"classId": cid}, {"classId": str(classroom_id)}], "status": "pending"}
        )
