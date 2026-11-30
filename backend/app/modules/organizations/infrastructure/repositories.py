import re
from datetime import UTC, datetime
from typing import Any

from bson import ObjectId
from pymongo.asynchronous.database import AsyncDatabase

from app.modules.organizations.application.interfaces import (
    IInvitationRepository,
    IMembershipRepository,
    IOrganizationRepository,
)
from app.modules.organizations.domain.entities import (
    Organization,
    OrganizationInvitation,
    OrganizationMembership,
    OrganizationStatus,
)


def _to_object_id_or_str(val: str) -> Any:
    try:
        return ObjectId(val)
    except Exception:
        return val


class PyMongoOrganizationRepository(IOrganizationRepository):
    def __init__(self, db: AsyncDatabase):
        self.collection = db["organizations"]

    def _doc_to_entity(self, doc: dict[str, Any]) -> Organization:
        return Organization(
            id=str(doc.get("_id", "")),
            name=str(doc.get("name", "")),
            normalized_name=str(doc.get("normalizedName") or doc.get("normalized_name", "")),
            status=str(doc.get("status", OrganizationStatus.ACTIVE.value)),
            settings=doc.get("settings", {}),
            created_at=doc.get("createdAt") or doc.get("created_at") or datetime.now(UTC),
            updated_at=doc.get("updatedAt") or doc.get("updated_at") or datetime.now(UTC),
        )

    async def create(self, organization: Organization) -> Organization:
        doc = {
            "name": organization.name,
            "normalizedName": organization.normalized_name,
            "status": organization.status,
            "settings": organization.settings,
            "createdAt": organization.created_at,
            "updatedAt": organization.updated_at,
        }
        res = await self.collection.insert_one(doc)
        organization.id = str(res.inserted_id)
        return organization

    async def get_by_id(self, organization_id: str) -> Organization | None:
        query_id = _to_object_id_or_str(organization_id)
        doc = await self.collection.find_one({"_id": query_id})
        return self._doc_to_entity(doc) if doc else None

    async def get_by_normalized_name(self, normalized_name: str) -> Organization | None:
        doc = await self.collection.find_one(
            {
                "$or": [
                    {"normalizedName": normalized_name},
                    {"normalized_name": normalized_name},
                ]
            }
        )
        return self._doc_to_entity(doc) if doc else None

    async def search_active(self, query: str, limit: int = 10) -> list[Organization]:
        cleaned_query = query.strip().lower()
        match_filter: dict[str, Any] = {"status": OrganizationStatus.ACTIVE.value}

        if cleaned_query:
            escaped = re.escape(cleaned_query)
            match_filter["$or"] = [
                {"normalizedName": {"$regex": escaped}},
                {"normalized_name": {"$regex": escaped}},
                {"name": {"$regex": escaped, "$options": "i"}},
            ]

        cursor = (
            self.collection.find(match_filter).sort([("createdAt", -1), ("name", 1)]).limit(limit)
        )
        docs = await cursor.to_list(length=limit)
        return [self._doc_to_entity(d) for d in docs]

    async def list_all(
        self, status: str | None = None, query: str | None = None
    ) -> list[Organization]:
        filter_dict: dict[str, Any] = {}
        if status and status != "all":
            filter_dict["status"] = status
        if query:
            escaped = re.escape(query.strip().lower())
            filter_dict["$or"] = [
                {"normalizedName": {"$regex": escaped}},
                {"normalized_name": {"$regex": escaped}},
                {"name": {"$regex": escaped, "$options": "i"}},
            ]

        cursor = self.collection.find(filter_dict).sort([("createdAt", -1), ("name", 1)])
        docs = await cursor.to_list(length=200)
        return [self._doc_to_entity(d) for d in docs]

    async def update(self, organization: Organization) -> Organization:
        query_id = _to_object_id_or_str(organization.id)
        update_data = {
            "name": organization.name,
            "normalizedName": organization.normalized_name,
            "status": organization.status,
            "settings": organization.settings,
            "updatedAt": datetime.now(UTC),
        }
        await self.collection.update_one({"_id": query_id}, {"$set": update_data})
        return organization

    async def delete(self, organization_id: str) -> bool:
        query_id = _to_object_id_or_str(organization_id)
        res = await self.collection.delete_one({"_id": query_id})
        return res.deleted_count > 0


class PyMongoMembershipRepository(IMembershipRepository):
    def __init__(self, db: AsyncDatabase):
        self.collection = db["organization_memberships"]

    async def list_active_student_ids(self, organization_id: str | None) -> list[str]:
        filters: dict[str, Any] = {"role": "student", "status": "active"}
        if organization_id:
            filters["organization_id"] = {
                "$in": [organization_id, _to_object_id_or_str(organization_id)]
            }
        ids = await self.collection.distinct("user_id", filters)
        return [str(user_id) for user_id in ids if user_id]

    def _doc_to_entity(self, doc: dict[str, Any]) -> OrganizationMembership:
        return OrganizationMembership(
            id=str(doc.get("_id", "")),
            organization_id=str(doc.get("organization_id", "")),
            user_id=str(doc.get("user_id", "")),
            role=str(doc.get("role", "student")),
            status=str(doc.get("status", "active")),
            created_at=doc.get("created_at") or doc.get("createdAt") or datetime.now(UTC),
            updated_at=doc.get("updated_at") or doc.get("updatedAt") or datetime.now(UTC),
        )

    async def create(self, membership: OrganizationMembership) -> OrganizationMembership:
        doc = {
            "organization_id": _to_object_id_or_str(membership.organization_id),
            "user_id": _to_object_id_or_str(membership.user_id),
            "role": membership.role,
            "status": membership.status,
            "created_at": membership.created_at,
            "updated_at": membership.updated_at,
        }
        res = await self.collection.insert_one(doc)
        membership.id = str(res.inserted_id)
        return membership

    async def get_by_id(self, membership_id: str) -> OrganizationMembership | None:
        query_id = _to_object_id_or_str(membership_id)
        doc = await self.collection.find_one({"_id": query_id})
        return self._doc_to_entity(doc) if doc else None

    async def get_by_user_and_org(
        self, user_id: str, organization_id: str
    ) -> OrganizationMembership | None:
        uid = _to_object_id_or_str(user_id)
        oid = _to_object_id_or_str(organization_id)
        doc = await self.collection.find_one(
            {
                "$or": [
                    {"user_id": uid, "organization_id": oid},
                    {"user_id": str(user_id), "organization_id": str(organization_id)},
                ]
            }
        )
        return self._doc_to_entity(doc) if doc else None

    async def list_by_user(self, user_id: str) -> list[OrganizationMembership]:
        uid = _to_object_id_or_str(user_id)
        cursor = self.collection.find({"$or": [{"user_id": uid}, {"user_id": str(user_id)}]}).sort(
            "created_at", -1
        )
        docs = await cursor.to_list(length=100)
        return [self._doc_to_entity(d) for d in docs]

    async def list_by_org(
        self, organization_id: str, status: str | None = None
    ) -> list[OrganizationMembership]:
        oid = _to_object_id_or_str(organization_id)
        query: dict[str, Any] = {
            "$or": [{"organization_id": oid}, {"organization_id": str(organization_id)}]
        }
        if status:
            query["status"] = status
        cursor = self.collection.find(query).sort("created_at", -1)
        docs = await cursor.to_list(length=500)
        return [self._doc_to_entity(d) for d in docs]

    async def update(self, membership: OrganizationMembership) -> OrganizationMembership:
        query_id = _to_object_id_or_str(membership.id)
        update_data = {
            "role": membership.role,
            "status": membership.status,
            "updated_at": datetime.now(UTC),
        }
        await self.collection.update_one({"_id": query_id}, {"$set": update_data})
        return membership

    async def delete(self, user_id: str, organization_id: str) -> bool:
        uid = _to_object_id_or_str(user_id)
        oid = _to_object_id_or_str(organization_id)
        res = await self.collection.delete_one(
            {
                "$or": [
                    {"user_id": uid, "organization_id": oid},
                    {"user_id": str(user_id), "organization_id": str(organization_id)},
                ]
            }
        )
        return res.deleted_count > 0


class PyMongoInvitationRepository(IInvitationRepository):
    def __init__(self, db: AsyncDatabase):
        self.collection = db["organization_invitations"]

    def _doc_to_entity(self, doc: dict[str, Any]) -> OrganizationInvitation:
        return OrganizationInvitation(
            id=str(doc.get("_id", "")),
            organization_id=str(doc.get("organization_id", "")),
            email=str(doc.get("email", "")),
            role=str(doc.get("role", "student")),
            token_hash=str(doc.get("token_hash", "")),
            status=str(doc.get("status", "pending")),
            expires_at=doc.get("expires_at") or datetime.now(UTC),
            invited_by=str(doc.get("invited_by")) if doc.get("invited_by") else None,
            created_at=doc.get("created_at") or datetime.now(UTC),
            updated_at=doc.get("updated_at") or datetime.now(UTC),
        )

    async def create(self, invitation: OrganizationInvitation) -> OrganizationInvitation:
        doc = {
            "organization_id": _to_object_id_or_str(invitation.organization_id),
            "email": invitation.email.lower().strip(),
            "role": invitation.role,
            "token_hash": invitation.token_hash,
            "status": invitation.status,
            "expires_at": invitation.expires_at,
            "invited_by": _to_object_id_or_str(invitation.invited_by)
            if invitation.invited_by
            else None,
            "created_at": invitation.created_at,
            "updated_at": invitation.updated_at,
        }
        res = await self.collection.insert_one(doc)
        invitation.id = str(res.inserted_id)
        return invitation

    async def get_by_token_hash(self, token_hash: str) -> OrganizationInvitation | None:
        doc = await self.collection.find_one({"token_hash": token_hash})
        return self._doc_to_entity(doc) if doc else None

    async def get_by_org_and_email(
        self, organization_id: str, email: str
    ) -> OrganizationInvitation | None:
        oid = _to_object_id_or_str(organization_id)
        doc = await self.collection.find_one(
            {
                "email": email.lower().strip(),
                "$or": [{"organization_id": oid}, {"organization_id": str(organization_id)}],
            }
        )
        return self._doc_to_entity(doc) if doc else None

    async def update(self, invitation: OrganizationInvitation) -> OrganizationInvitation:
        query_id = _to_object_id_or_str(invitation.id)
        update_data = {
            "status": invitation.status,
            "updated_at": datetime.now(UTC),
        }
        await self.collection.update_one({"_id": query_id}, {"$set": update_data})
        return invitation
