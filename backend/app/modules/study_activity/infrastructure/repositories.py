from datetime import UTC, datetime, timedelta
from typing import Any

from bson import ObjectId
from pymongo.asynchronous.database import AsyncDatabase

from app.modules.study_activity.application.dtos import StudyHeatmapDayDTO
from app.modules.study_activity.application.interfaces import IStudyActivityRepository
from app.modules.study_activity.domain.entities import StudyActivityEvent, StudyActivityType
from app.modules.study_activity.domain.heatmap import normalize_heatmap_entries


def _to_object_id_or_str(val: str) -> Any:
    try:
        return ObjectId(val)
    except Exception:
        return val


class PyMongoStudyActivityRepository(IStudyActivityRepository):
    def __init__(self, db: AsyncDatabase):
        self.collection = db["study_activities"]
        self.users = db["users"]

    def _doc_to_entity(self, doc: dict[str, Any]) -> StudyActivityEvent:
        return StudyActivityEvent(
            id=str(doc.get("_id", "")),
            student_id=str(doc.get("studentId", "")),
            organization_id=str(doc.get("organizationId")) if doc.get("organizationId") else None,
            event_type=str(doc.get("eventType", StudyActivityType.STUDY_VISIT.value)),
            source_resource_type=str(doc.get("sourceResourceType"))
            if doc.get("sourceResourceType")
            else None,
            source_resource_id=str(doc.get("sourceResourceId"))
            if doc.get("sourceResourceId")
            else None,
            duration_minutes=int(doc.get("durationMinutes", 0)),
            metadata=doc.get("metadata", {}),
            occurred_at=doc.get("occurredAt") or datetime.now(UTC),
            recorded_at=doc.get("recordedAt") or datetime.now(UTC),
        )

    async def record_event(self, event: StudyActivityEvent) -> StudyActivityEvent:
        oid = _to_object_id_or_str(event.organization_id) if event.organization_id else None
        doc = {
            "studentId": str(event.student_id),
            "organizationId": oid,
            "eventType": event.event_type,
            "sourceResourceType": event.source_resource_type,
            "sourceResourceId": event.source_resource_id,
            "durationMinutes": event.duration_minutes,
            "metadata": event.metadata,
            "occurredAt": event.occurred_at,
            "recordedAt": event.recorded_at,
        }
        res = await self.collection.insert_one(doc)
        event.id = str(res.inserted_id)

        # Also update user's daily studyHeatmap record in users collection
        # for backward compatibility
        if event.duration_minutes > 0 or event.event_type == StudyActivityType.STUDY_VISIT.value:
            day_str = event.occurred_at.strftime("%Y-%m-%d")
            min_inc = max(event.duration_minutes, 1)

            # Atomic positional increment if day exists, else push
            uid = _to_object_id_or_str(event.student_id)
            user_match = await self.users.find_one(
                {
                    "$or": [{"_id": uid}, {"email": str(event.student_id).lower().strip()}],
                    "studyHeatmap.date": day_str,
                }
            )
            if user_match:
                await self.users.update_one(
                    {
                        "$or": [{"_id": uid}, {"email": str(event.student_id).lower().strip()}],
                        "studyHeatmap.date": day_str,
                    },
                    {"$inc": {"studyHeatmap.$.minutesSpent": min_inc}},
                )
            else:
                await self.users.update_one(
                    {"$or": [{"_id": uid}, {"email": str(event.student_id).lower().strip()}]},
                    {"$push": {"studyHeatmap": {"date": day_str, "minutesSpent": min_inc}}},
                )

        return event

    async def find_recent_duplicate(
        self,
        student_id: str,
        event_type: str,
        source_resource_id: str | None,
        window_seconds: int = 300,
    ) -> StudyActivityEvent | None:
        cutoff = datetime.now(UTC) - timedelta(seconds=window_seconds)
        filter_dict: dict[str, Any] = {
            "studentId": str(student_id),
            "eventType": event_type,
            "occurredAt": {"$gte": cutoff},
        }
        if source_resource_id:
            filter_dict["sourceResourceId"] = source_resource_id

        doc = await self.collection.find_one(filter_dict)
        return self._doc_to_entity(doc) if doc else None

    async def get_heatmap_days(
        self, student_id: str, start_date: datetime, end_date: datetime
    ) -> list[StudyHeatmapDayDTO]:
        # Aggregate from study_activities
        pipeline = [
            {
                "$match": {
                    "studentId": str(student_id),
                    "occurredAt": {"$gte": start_date, "$lte": end_date},
                }
            },
            {
                "$group": {
                    "_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$occurredAt"}},
                    "minutesSpent": {"$sum": "$durationMinutes"},
                    "eventsCount": {"$sum": 1},
                }
            },
            {"$sort": {"_id": 1}},
        ]
        cursor = await self.collection.aggregate(pipeline)
        docs = await cursor.to_list(length=400)
        days_map: dict[str, StudyHeatmapDayDTO] = {}
        for d in docs:
            day_str = d["_id"]
            days_map[day_str] = StudyHeatmapDayDTO(
                date=day_str,
                minutes_spent=int(d.get("minutesSpent", 0)),
                events_count=int(d.get("eventsCount", 0)),
            )

        # Merge with user's existing studyHeatmap array
        uid = _to_object_id_or_str(student_id)
        user_doc = await self.users.find_one(
            {"$or": [{"_id": uid}, {"email": str(student_id).lower().strip()}]},
            {"studyHeatmap": 1},
        )
        if user_doc and "studyHeatmap" in user_doc:
            for day, minutes in normalize_heatmap_entries(user_doc["studyHeatmap"]).items():
                d_str = day.isoformat()
                mins = int(minutes)
                if d_str in days_map:
                    if days_map[d_str].minutes_spent < mins:
                        days_map[d_str].minutes_spent = mins
                else:
                    days_map[d_str] = StudyHeatmapDayDTO(
                        date=d_str,
                        minutes_spent=mins,
                        events_count=1,
                    )

        sorted_days = sorted(days_map.values(), key=lambda x: x.date)
        return sorted_days
