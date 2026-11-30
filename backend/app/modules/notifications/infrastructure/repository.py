from datetime import UTC, datetime
from typing import Any

from bson import ObjectId
from pymongo.asynchronous.database import AsyncDatabase

from app.modules.notifications.application.inbox import NotificationItem


def _json_data(value: Any) -> Any:
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, datetime):
        date = value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
        return date.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    if isinstance(value, dict):
        return {key: _json_data(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_data(item) for item in value]
    return value


class PyMongoNotificationRepository:
    def __init__(self, db: AsyncDatabase):
        self.collection = db["notifications"]

    async def list_for_recipient(self, recipient_id: str) -> list[NotificationItem]:
        cursor = (
            self.collection.find({"recipientId": recipient_id})
            .sort([("createdAt", -1), ("_id", -1)])
            .limit(40)
        )
        return [
            NotificationItem(
                id=str(doc["_id"]),
                recipient_id=recipient_id,
                type=str(doc.get("type") or ""),
                title=str(doc.get("title") or ""),
                message=str(doc.get("message") or ""),
                data=_json_data(doc.get("data") or {}),
                read=bool(doc.get("read")),
                created_at=doc.get("createdAt"),
                handled_at=doc.get("handledAt"),
            )
            async for doc in cursor
        ]

    async def mark_as_read(self, recipient_id: str, notification_id: str) -> bool:
        result = await self.collection.update_one(
            {"_id": ObjectId(notification_id), "recipientId": recipient_id},
            {"$set": {"read": True, "updatedAt": datetime.now(UTC)}},
        )
        return result.matched_count == 1

    async def create_class_messages(
        self, recipient_ids: list[str], title: str, message: str, data: dict[str, str]
    ) -> int:
        now = datetime.now(UTC)
        result = await self.collection.insert_many(
            [
                {
                    "recipientId": recipient_id,
                    "type": "class_message",
                    "title": title,
                    "message": message,
                    "data": data,
                    "read": False,
                    "handledAt": None,
                    "createdAt": now,
                    "updatedAt": now,
                }
                for recipient_id in recipient_ids
            ]
        )
        return len(result.inserted_ids)
