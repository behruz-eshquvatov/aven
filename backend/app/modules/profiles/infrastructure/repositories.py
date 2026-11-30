from datetime import UTC, datetime
from typing import Any

from bson import ObjectId
from pymongo.asynchronous.database import AsyncDatabase

from app.modules.profiles.application.interfaces import (
    IStudentProfileRepository,
    ITeacherProfileRepository,
)
from app.modules.profiles.domain.entities import (
    PhoneExemption,
    StudentProfile,
    TeacherProfile,
)


def _to_object_id_or_str(val: str) -> Any:
    try:
        return ObjectId(val)
    except Exception:
        return val


class PyMongoStudentProfileRepository(IStudentProfileRepository):
    def __init__(self, db: AsyncDatabase):
        self.collection = db["studentprofiles"]

    def _doc_to_entity(self, doc: dict[str, Any]) -> StudentProfile:
        pe_data = doc.get("phoneExemption") or {}
        phone_exemption = PhoneExemption(
            is_exempt=bool(pe_data.get("isExempt", False)),
            exempt_until=pe_data.get("exemptUntil"),
            exemption_type=str(pe_data.get("exemptionType", "none")),
            granted_by_teacher_id=str(pe_data.get("grantedByTeacherId"))
            if pe_data.get("grantedByTeacherId")
            else None,
            granted_at=pe_data.get("grantedAt"),
        )
        return StudentProfile(
            id=str(doc.get("_id", "")),
            student_id=str(doc.get("studentId", "")),
            full_name=str(doc.get("fullName", "")),
            email=str(doc.get("email", "")),
            bio=str(doc.get("bio", "")),
            member_since=str(doc.get("memberSince", "April 2026")),
            target_band=doc.get("targetBand"),
            current_estimated_band=doc.get("currentEstimatedBand"),
            subscription=doc.get("subscription", {}),
            payment_method=doc.get("paymentMethod", {}),
            security=doc.get("security", {}),
            phone_exemption=phone_exemption,
            created_at=doc.get("createdAt") or datetime.now(UTC),
            updated_at=doc.get("updatedAt") or datetime.now(UTC),
        )

    async def get_by_student_id(self, student_id: str) -> StudentProfile | None:
        normalized = student_id.lower().strip()
        doc = await self.collection.find_one(
            {"$or": [{"studentId": normalized}, {"email": normalized}]}
        )
        return self._doc_to_entity(doc) if doc else None

    async def save(self, profile: StudentProfile) -> StudentProfile:
        normalized_id = profile.student_id.lower().strip()
        pe = profile.phone_exemption
        pe_dict = {
            "isExempt": pe.is_exempt,
            "exemptUntil": pe.exempt_until,
            "exemptionType": pe.exemption_type,
            "grantedByTeacherId": _to_object_id_or_str(pe.granted_by_teacher_id)
            if pe.granted_by_teacher_id
            else None,
            "grantedAt": pe.granted_at,
        }
        doc = {
            "studentId": normalized_id,
            "fullName": profile.full_name,
            "email": profile.email.lower().strip(),
            "bio": profile.bio,
            "memberSince": profile.member_since,
            "targetBand": profile.target_band,
            "currentEstimatedBand": profile.current_estimated_band,
            "subscription": profile.subscription,
            "paymentMethod": profile.payment_method,
            "security": profile.security,
            "phoneExemption": pe_dict,
            "updatedAt": datetime.now(UTC),
        }
        await self.collection.update_one(
            {"$or": [{"studentId": normalized_id}, {"email": normalized_id}]},
            {
                "$set": doc,
                "$setOnInsert": {"createdAt": profile.created_at},
            },
            upsert=True,
        )
        return profile


class PyMongoTeacherProfileRepository(ITeacherProfileRepository):
    def __init__(self, db: AsyncDatabase):
        self.users_col = db["users"]
        self.teacher_profiles_col = db["teacher_profiles"]

    async def get_by_teacher_id(self, teacher_id: str) -> TeacherProfile | None:
        # First check users collection for base identity & metadata
        query_id = _to_object_id_or_str(teacher_id)
        user_doc = await self.users_col.find_one(
            {"$or": [{"_id": query_id}, {"email": teacher_id.lower().strip()}]}
        )
        if not user_doc:
            return None

        # Check teacher_profiles for extra professional metadata
        t_doc = await self.teacher_profiles_col.find_one(
            {"$or": [{"teacherId": str(user_doc["_id"])}, {"email": user_doc.get("email", "")}]}
        )

        return TeacherProfile(
            id=str(user_doc.get("_id", "")),
            teacher_id=str(user_doc.get("_id", "")),
            full_name=str(user_doc.get("fullName", "")),
            email=str(user_doc.get("email", "")),
            bio=str(t_doc.get("bio", user_doc.get("bio", "")))
            if t_doc
            else str(user_doc.get("bio", "")),
            specialization=str(t_doc.get("specialization", "IELTS Preparation"))
            if t_doc
            else "IELTS Preparation",
            teaching_experience_years=int(t_doc.get("teachingExperienceYears", 5)) if t_doc else 5,
            created_at=user_doc.get("createdAt") or datetime.now(UTC),
            updated_at=user_doc.get("updatedAt") or datetime.now(UTC),
        )

    async def save(self, profile: TeacherProfile) -> TeacherProfile:
        query_id = _to_object_id_or_str(profile.teacher_id)
        now = datetime.now(UTC)

        # Update base user record
        await self.users_col.update_one(
            {"$or": [{"_id": query_id}, {"email": profile.email.lower().strip()}]},
            {"$set": {"fullName": profile.full_name, "updatedAt": now}},
        )

        # Upsert teacher metadata in teacher_profiles
        doc = {
            "teacherId": str(profile.teacher_id),
            "email": profile.email.lower().strip(),
            "bio": profile.bio,
            "specialization": profile.specialization,
            "teachingExperienceYears": profile.teaching_experience_years,
            "updatedAt": now,
        }
        await self.teacher_profiles_col.update_one(
            {"teacherId": str(profile.teacher_id)},
            {"$set": doc, "$setOnInsert": {"createdAt": now}},
            upsert=True,
        )
        return profile
