import hashlib
import re
from datetime import UTC, datetime
from typing import Any

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError

from app.modules.identity.application.interfaces import (
    IEmailOtpRepository,
    IRefreshSessionRepository,
    IUserRepository,
)
from app.modules.identity.domain.entities import EmailOtp, RefreshSession, User
from app.modules.identity.domain.exceptions import UserAlreadyExistsException


def _to_object_id_or_str(val: str) -> Any:
    if ObjectId.is_valid(val):
        return ObjectId(val)
    return val


def _doc_to_user(doc: dict[str, Any]) -> User:
    organization_id = doc.get("organizationId") or doc.get("organization_id")
    return User(
        id=str(doc["_id"]),
        email=str(doc.get("email", "")).lower().strip(),
        password_hash=str(doc.get("password") or doc.get("password_hash") or ""),
        full_name=str(doc.get("fullName") or doc.get("full_name") or ""),
        role=str(doc.get("role", "student")),
        organization_id=str(organization_id) if organization_id else None,
        organization_name=doc.get("organizationName") or doc.get("organization") or "",
        is_active=bool(
            doc.get("isActive", True) if "isActive" in doc else doc.get("is_active", True)
        ),
        created_at=doc.get("createdAt") or doc.get("created_at") or datetime.now(UTC),
        updated_at=doc.get("updatedAt") or doc.get("updated_at") or datetime.now(UTC),
        reset_password_token_hash=doc.get("resetPasswordTokenHash")
        or doc.get("reset_password_token_hash"),
        reset_password_expires_at=doc.get("resetPasswordExpiresAt")
        or doc.get("reset_password_expires_at"),
        legacy_refresh_token_hash=doc.get("refreshTokenHash") or doc.get("refresh_token_hash"),
        study_heatmap=doc.get("studyHeatmap", []),
    )


class PyMongoUserRepository(IUserRepository):
    def __init__(self, db: AsyncDatabase):
        self.collection = db["users"]
        self.profiles = db["studentprofiles"]

    async def get_by_id(self, user_id: str) -> User | None:
        query_id = _to_object_id_or_str(user_id)
        doc = await self.collection.find_one({"_id": query_id})
        return _doc_to_user(doc) if doc else None

    async def get_by_email(self, email: str) -> User | None:
        doc = await self.collection.find_one({"email": email.strip().lower()})
        return _doc_to_user(doc) if doc else None

    async def get_study_heatmap_entries(self, student_id: str) -> list[dict[str, Any]]:
        account = await self.collection.find_one(
            {"_id": _to_object_id_or_str(student_id)}, {"studyHeatmap": 1}
        )
        entries = account.get("studyHeatmap") if account else None
        return (
            [entry for entry in entries if isinstance(entry, dict)]
            if isinstance(entries, list)
            else []
        )

    @staticmethod
    def _active_heatmap_account(user_id: str) -> dict[str, Any]:
        return {
            "_id": _to_object_id_or_str(user_id),
            "role": {"$in": ["student", "teacher"]},
            "$or": [
                {"isActive": True},
                {"isActive": {"$exists": False}, "is_active": {"$ne": False}},
            ],
        }

    async def get_study_heatmap_snapshot(self, user_id: str) -> dict[str, Any] | None:
        return await self.collection.find_one(
            self._active_heatmap_account(user_id),
            {"_id": 0, "studyHeatmap": 1, "studyTimeReceipts": 1},
        )

    async def compare_and_set_study_heatmap(
        self,
        user_id: str,
        snapshot: dict[str, Any],
        entries: list[dict[str, Any]],
        *,
        receipts: list[dict[str, Any]] | None = None,
    ) -> bool:
        query = self._active_heatmap_account(user_id)
        fields = {"studyHeatmap": entries, "updatedAt": datetime.now(UTC)}
        if receipts is not None:
            fields["studyTimeReceipts"] = receipts
        for field in fields.keys() - {"updatedAt"}:
            query[field] = (
                {"$eq": snapshot[field], "$exists": True}
                if field in snapshot
                else {"$exists": False}
            )
        result = await self.collection.update_one(query, {"$set": fields})
        return result.matched_count == 1

    async def list_classroom_students(
        self, student_ids: list[str], organization_id: str | None, *, active_only: bool = False
    ) -> list[dict[str, Any]]:
        if not student_ids:
            return []
        ids = [*student_ids, *(_to_object_id_or_str(value) for value in student_ids)]
        query: dict[str, Any] = {"_id": {"$in": ids}, "role": "student"}
        if active_only:
            query["$or"] = [{"isActive": True}, {"isActive": {"$exists": False}, "is_active": True}]
        if organization_id:
            values = [None, "", organization_id, _to_object_id_or_str(organization_id)]
            query.update({"organizationId": {"$in": values}, "organization_id": {"$in": values}})
        return await self.collection.find(
            query, {"fullName": 1, "full_name": 1, "email": 1}
        ).to_list()

    async def search_active_students(
        self, organization_id: str | None, query: str, organization_member_ids: list[str]
    ) -> list[dict[str, Any]]:
        # Legacy and Python accounts can use different organization field names.
        organization_values = (
            [organization_id, _to_object_id_or_str(organization_id)]
            if organization_id
            else [None, ""]
        )
        unscoped = {"organizationId": {"$in": [None, ""]}, "organization_id": {"$in": [None, ""]}}
        member_ids = [
            *organization_member_ids,
            *(_to_object_id_or_str(value) for value in organization_member_ids),
        ]
        organization_filter: dict[str, Any] = {**unscoped, "_id": {"$nin": member_ids}}
        if organization_id:
            allowed: list[dict[str, Any]] = [
                {"organizationId": {"$in": organization_values}},
                {
                    "organizationId": {"$in": [None, ""]},
                    "organization_id": {"$in": organization_values},
                },
            ]
            if organization_member_ids:
                allowed.append({**unscoped, "_id": {"$in": member_ids}})
            organization_filter = {"$or": allowed}
        filters: dict[str, Any] = {
            "role": "student",
            "$and": [
                {"$or": [{"isActive": True}, {"isActive": {"$exists": False}, "is_active": True}]},
                organization_filter,
            ],
        }
        if query:
            pattern = {"$regex": re.escape(query), "$options": "i"}
            filters["$or"] = [{"fullName": pattern}, {"full_name": pattern}, {"email": pattern}]
        cursor = (
            self.collection.find(filters, {"fullName": 1, "full_name": 1, "email": 1})
            .sort([("fullName", 1), ("full_name", 1), ("_id", 1)])
            .limit(40)
        )
        return await cursor.to_list(length=40)

    async def create(self, user: User) -> User:
        user_doc: dict[str, Any] = {
            "fullName": user.full_name,
            "email": user.email.lower().strip(),
            "password": user.password_hash,
            "role": user.role,
            "organization": user.organization_name or "",
            "organizationId": _to_object_id_or_str(user.organization_id)
            if user.organization_id
            else None,
            "organizationName": user.organization_name or "",
            "isActive": user.is_active,
            "studyHeatmap": user.study_heatmap,
            "createdAt": user.created_at,
            "updatedAt": user.updated_at,
        }
        try:
            res = await self.collection.insert_one(user_doc)
        except DuplicateKeyError as err:
            raise UserAlreadyExistsException(user.email) from err
        user.id = str(res.inserted_id)

        # For student roles, initialize default profile in studentprofiles
        # to preserve legacy compatibility
        if user.role == "student":
            profile_doc = {
                "studentId": user.email.lower().strip(),
                "fullName": user.full_name,
                "email": user.email.lower().strip(),
                "bio": "",
                "memberSince": datetime.now(UTC).strftime("%B %Y"),
                "subscription": {
                    "planName": "Student subscription",
                    "monthlyPrice": 19,
                    "teacherMonthlyPrice": 39,
                    "status": "Active subscription",
                    "benefits": [
                        "Skill-based Listening, Reading, and Writing practice",
                        "Structured feedback with weak-pattern visibility",
                        "Progress tracking, timing behavior, and retry history",
                    ],
                },
                "paymentMethod": {
                    "cardMasked": "**** **** **** 4821",
                    "label": "Primary payment method",
                },
                "security": {
                    "passwordMasked": "************",
                    "lastUpdatedLabel": "",
                },
                "billingHistory": [],
                "createdAt": datetime.now(UTC),
                "updatedAt": datetime.now(UTC),
            }
            await self.profiles.update_one(
                {"studentId": user.email.lower().strip()},
                {"$setOnInsert": profile_doc},
                upsert=True,
            )

        return user

    async def update(self, user: User) -> User:
        query_id = _to_object_id_or_str(user.id)
        update_data = {
            "fullName": user.full_name,
            "email": user.email.lower().strip(),
            "role": user.role,
            "organizationId": _to_object_id_or_str(user.organization_id)
            if user.organization_id
            else None,
            "organizationName": user.organization_name,
            "isActive": user.is_active,
            "updatedAt": datetime.now(UTC),
        }
        if user.reset_password_token_hash is not None:
            update_data["resetPasswordTokenHash"] = user.reset_password_token_hash
            update_data["resetPasswordExpiresAt"] = user.reset_password_expires_at

        await self.collection.update_one({"_id": query_id}, {"$set": update_data})
        return user

    async def update_password(self, user_id: str, new_password_hash: str) -> bool:
        query_id = _to_object_id_or_str(user_id)
        result = await self.collection.update_one(
            {"_id": query_id},
            {
                "$set": {
                    "password": new_password_hash,
                    "resetPasswordTokenHash": "",
                    "resetPasswordExpiresAt": None,
                    "updatedAt": datetime.now(UTC),
                }
            },
        )
        return result.modified_count > 0

    async def update_legacy_refresh_token_hash(self, user_id: str, new_hash: str) -> None:
        query_id = _to_object_id_or_str(user_id)
        await self.collection.update_one(
            {"_id": query_id},
            {"$set": {"refreshTokenHash": new_hash, "updatedAt": datetime.now(UTC)}},
        )


class PyMongoRefreshSessionRepository(IRefreshSessionRepository):
    def __init__(self, db: AsyncDatabase):
        self.collection = db["refresh_sessions"]

    async def create(self, session: RefreshSession) -> RefreshSession:
        doc = {
            "user_id": session.user_id,
            "session_family_id": session.session_family_id,
            "current_token_hash": session.current_token_hash,
            "previous_token_hashes": session.previous_token_hashes,
            "is_revoked": session.is_revoked,
            "revoked_reason": session.revoked_reason,
            "expires_at": session.expires_at,
            "created_at": session.created_at,
            "updated_at": session.updated_at,
            "user_agent": session.user_agent,
            "ip_address": session.ip_address,
        }
        res = await self.collection.insert_one(doc)
        session.id = str(res.inserted_id)
        return session

    async def get_by_family_id(self, family_id: str) -> RefreshSession | None:
        doc = await self.collection.find_one({"session_family_id": family_id})
        return self._to_session(doc) if doc else None

    async def get_by_token_hash(self, token_hash: str) -> RefreshSession | None:
        # Search either current_token_hash or in previous_token_hashes (for reuse detection)
        doc = await self.collection.find_one(
            {
                "$or": [
                    {"current_token_hash": token_hash},
                    {"previous_token_hashes": token_hash},
                ]
            }
        )
        return self._to_session(doc) if doc else None

    async def update(self, session: RefreshSession) -> None:
        query_id = _to_object_id_or_str(session.id)
        update_fields: dict[str, Any] = {
            "current_token_hash": session.current_token_hash,
            "previous_token_hashes": session.previous_token_hashes,
            "revoked_reason": session.revoked_reason,
            "expires_at": session.expires_at,
            "updated_at": session.updated_at,
        }
        # Security invariant: Never set is_revoked: False in an update
        if session.is_revoked:
            update_fields["is_revoked"] = True
        await self.collection.update_one(
            {"_id": query_id},
            {"$set": update_fields},
        )

    async def rotate_session(
        self,
        session_id: str,
        expected_token_hash: str,
        new_token_hash: str,
        new_expires_at: datetime,
    ) -> bool:
        """
        Atomically rotate refresh session using compare-and-set semantics.
        Guarantees:
        - Session is not revoked
        - Current token hash still matches expected_token_hash
        - Session is not expired
        - Atomic push of old hash into previous_token_hashes
        Returns True if rotated; False if revoked, expired, or concurrently rotated.
        """
        now = datetime.now(UTC)
        query_id = _to_object_id_or_str(session_id)
        result = await self.collection.update_one(
            {
                "_id": query_id,
                "is_revoked": {"$ne": True},
                "current_token_hash": expected_token_hash,
                "expires_at": {"$gt": now},
            },
            {
                "$push": {"previous_token_hashes": expected_token_hash},
                "$set": {
                    "current_token_hash": new_token_hash,
                    "expires_at": new_expires_at,
                    "updated_at": now,
                },
            },
        )
        return result.modified_count > 0

    async def revoke_session(self, session_id: str, reason: str = "revoked") -> bool:
        """Atomically revoke a single session."""
        query_id = _to_object_id_or_str(session_id)
        result = await self.collection.update_one(
            {"_id": query_id},
            {
                "$set": {
                    "is_revoked": True,
                    "revoked_reason": reason,
                    "updated_at": datetime.now(UTC),
                }
            },
        )
        return result.matched_count > 0

    async def revoke_family(self, family_id: str, reason: str = "revoked") -> None:
        await self.collection.update_many(
            {"session_family_id": family_id},
            {
                "$set": {
                    "is_revoked": True,
                    "revoked_reason": reason,
                    "updated_at": datetime.now(UTC),
                }
            },
        )

    async def revoke_all_user_sessions(self, user_id: str, reason: str = "revoked") -> None:
        user_queries = [str(user_id)]
        if ObjectId.is_valid(user_id):
            user_queries.append(ObjectId(user_id))
        await self.collection.update_many(
            {"user_id": {"$in": user_queries}},
            {
                "$set": {
                    "is_revoked": True,
                    "revoked_reason": reason,
                    "updated_at": datetime.now(UTC),
                }
            },
        )

    @staticmethod
    def _to_session(doc: dict[str, Any]) -> RefreshSession:
        return RefreshSession(
            id=str(doc["_id"]),
            user_id=str(doc["user_id"]),
            session_family_id=str(doc["session_family_id"]),
            current_token_hash=str(doc["current_token_hash"]),
            previous_token_hashes=list(doc.get("previous_token_hashes", [])),
            is_revoked=bool(doc.get("is_revoked", False)),
            revoked_reason=doc.get("revoked_reason"),
            expires_at=doc.get("expires_at", datetime.now(UTC)),
            created_at=doc.get("created_at", datetime.now(UTC)),
            updated_at=doc.get("updated_at", datetime.now(UTC)),
            user_agent=doc.get("user_agent"),
            ip_address=doc.get("ip_address"),
        )


class PyMongoEmailOtpRepository(IEmailOtpRepository):
    def __init__(self, db: AsyncDatabase):
        self.collection = db["emailotps"]

    async def create(self, otp: EmailOtp) -> EmailOtp:
        now = datetime.now(UTC)
        type_str = (
            "registration"
            if otp.purpose == "register"
            else ("password_reset" if otp.purpose == "reset_password" else "email_change")
        )
        doc = {
            "email": otp.email.strip().lower(),
            "otp_hash": otp.otp_hash,
            "codeHash": otp.otp_hash,
            "purpose": otp.purpose,
            "type": type_str,
            "metadata": otp.metadata,
            "registrationData": otp.metadata,
            "attempts": otp.attempts,
            "max_attempts": otp.max_attempts,
            "maxAttempts": otp.max_attempts,
            "is_consumed": otp.is_consumed,
            "expires_at": otp.expires_at,
            "expiresAt": otp.expires_at,
            "created_at": otp.created_at,
            "createdAt": otp.created_at,
            "updatedAt": now,
        }
        res = await self.collection.insert_one(doc)
        otp.id = str(res.inserted_id)
        return otp

    async def get_latest_usable(self, email: str, purpose: str = "register") -> EmailOtp | None:
        now = datetime.now(UTC)
        type_variants = [purpose]
        if purpose == "register":
            type_variants.append("registration")
        elif purpose == "reset_password":
            type_variants.append("password_reset")
        elif purpose == "change_email":
            type_variants.append("email_change")

        doc = await self.collection.find_one(
            {
                "email": email.strip().lower(),
                "$or": [
                    {"purpose": {"$in": type_variants}},
                    {"type": {"$in": type_variants}},
                ],
                "is_consumed": {"$ne": True},
                "$and": [
                    {
                        "$or": [
                            {"expires_at": {"$gt": now}},
                            {"expiresAt": {"$gt": now}},
                        ]
                    }
                ],
            },
            sort=[("createdAt", -1), ("created_at", -1)],
        )
        return self._to_otp(doc) if doc else None

    async def consume_valid_otp(
        self, email: str, raw_code: str, purpose: str = "register"
    ) -> EmailOtp | None:
        """
        Atomically find and delete a valid, matching, unexpired, unconsumed OTP.
        Guarantees single-use semantics even under concurrent requests.
        """
        now = datetime.now(UTC)
        type_variants = [purpose]
        if purpose == "register":
            type_variants.append("registration")
        elif purpose == "reset_password":
            type_variants.append("password_reset")
        elif purpose == "change_email":
            type_variants.append("email_change")

        code_hash = hashlib.sha256(raw_code.strip().encode("utf-8")).hexdigest()

        doc = await self.collection.find_one_and_delete(
            {
                "email": email.strip().lower(),
                "is_consumed": {"$ne": True},
                "$and": [
                    {
                        "$or": [
                            {"purpose": {"$in": type_variants}},
                            {"type": {"$in": type_variants}},
                        ]
                    },
                    {
                        "$or": [
                            {"otp_hash": code_hash},
                            {"codeHash": code_hash},
                        ]
                    },
                    {
                        "$or": [
                            {"expires_at": {"$gt": now}},
                            {"expiresAt": {"$gt": now}},
                        ]
                    },
                    {
                        "$or": [
                            {"attempts": {"$lt": 5}},
                            {"attempts": {"$exists": False}},
                        ]
                    },
                ],
            },
            sort=[("createdAt", -1), ("created_at", -1)],
        )
        if doc:
            otp = self._to_otp(doc)
            otp.is_consumed = True
            return otp
        return None

    async def record_failed_attempt(
        self, email: str, purpose: str = "register", max_attempts: int = 5
    ) -> int | None:
        """
        Atomically increment failed attempts for the active OTP using MongoDB $inc.
        Enforces maximum-attempt boundary through update filter.
        Returns:
          - New attempt count (int) if incremented.
          - None if no active/unexpired/unconsumed OTP exists or limit already reached.
        """
        now = datetime.now(UTC)
        type_variants = [purpose]
        if purpose == "register":
            type_variants.append("registration")
        elif purpose == "reset_password":
            type_variants.append("password_reset")
        elif purpose == "change_email":
            type_variants.append("email_change")

        res = await self.collection.find_one_and_update(
            {
                "email": email.strip().lower(),
                "is_consumed": {"$ne": True},
                "$or": [
                    {"purpose": {"$in": type_variants}},
                    {"type": {"$in": type_variants}},
                ],
                "$and": [
                    {
                        "$or": [
                            {"expires_at": {"$gt": now}},
                            {"expiresAt": {"$gt": now}},
                        ]
                    },
                    {
                        "$or": [
                            {"attempts": {"$lt": max_attempts}},
                            {"attempts": {"$exists": False}},
                        ]
                    },
                ],
            },
            {
                "$inc": {"attempts": 1},
                "$set": {"updatedAt": now},
            },
            sort=[("createdAt", -1), ("created_at", -1)],
            return_document=ReturnDocument.AFTER,
        )
        if res:
            return int(res.get("attempts", 0))
        return None

    async def update(self, otp: EmailOtp) -> None:
        query_id = _to_object_id_or_str(otp.id)
        if otp.is_consumed:
            # Express deletes consumed OTPs to prevent reuse
            await self.collection.delete_one({"_id": query_id})
        else:
            await self.collection.update_one(
                {"_id": query_id},
                {
                    "$set": {
                        "attempts": otp.attempts,
                        "is_consumed": otp.is_consumed,
                        "updatedAt": datetime.now(UTC),
                    }
                },
            )

    @staticmethod
    def _to_otp(doc: dict[str, Any]) -> EmailOtp:
        otp_hash = str(doc.get("otp_hash") or doc.get("codeHash") or "")
        purpose = str(doc.get("purpose") or doc.get("type") or "register")
        if purpose == "registration":
            purpose = "register"
        elif purpose == "password_reset":
            purpose = "reset_password"
        elif purpose == "email_change":
            purpose = "change_email"

        metadata = dict(doc.get("metadata") or doc.get("registrationData") or {})
        attempts = int(doc.get("attempts", 0))
        max_attempts = int(doc.get("max_attempts") or doc.get("maxAttempts") or 5)
        is_consumed = bool(doc.get("is_consumed", False))
        expires_at = doc.get("expires_at") or doc.get("expiresAt") or datetime.now(UTC)
        created_at = doc.get("created_at") or doc.get("createdAt") or datetime.now(UTC)

        return EmailOtp(
            id=str(doc["_id"]),
            email=str(doc["email"]),
            otp_hash=otp_hash,
            purpose=purpose,
            metadata=metadata,
            attempts=attempts,
            max_attempts=max_attempts,
            is_consumed=is_consumed,
            expires_at=expires_at,
            created_at=created_at,
        )
