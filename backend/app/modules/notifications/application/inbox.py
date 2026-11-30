from datetime import UTC, datetime
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field, JsonValue, field_serializer
from pydantic.alias_generators import to_camel


class NotificationItem(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    id: str = Field(serialization_alias="_id")
    recipient_id: str
    type: str
    title: str
    message: str
    data: JsonValue
    read: bool
    created_at: datetime | None
    handled_at: datetime | None

    @field_serializer("created_at", "handled_at", when_used="json")
    def serialize_date(self, value: datetime | None) -> str | None:
        if value is None:
            return None
        value = value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
        return value.isoformat(timespec="milliseconds").replace("+00:00", "Z")


class NotificationInbox(BaseModel):
    notifications: list[NotificationItem]


class NotificationRepository(Protocol):
    async def list_for_recipient(self, recipient_id: str) -> list[NotificationItem]: ...

    async def mark_as_read(self, recipient_id: str, notification_id: str) -> bool: ...


class NotificationInboxService:
    def __init__(self, repository: NotificationRepository):
        self.repository = repository

    async def list_inbox(self, recipient_id: str) -> NotificationInbox:
        return NotificationInbox(
            notifications=await self.repository.list_for_recipient(recipient_id)
        )

    async def mark_as_read(self, recipient_id: str, notification_id: str) -> bool:
        return await self.repository.mark_as_read(recipient_id, notification_id)
