from pymongo.asynchronous.database import AsyncDatabase

from app.modules.analytics.application.classroom_snapshot import StudentAnalyticsSnapshot


class PyMongoStudentAnalyticsRepository:
    def __init__(self, db: AsyncDatabase):
        self.snapshots = db["studentanalytics"]

    async def find_by_student_email(self, email: str) -> StudentAnalyticsSnapshot | None:
        document = await self.snapshots.find_one(
            {"studentId": email},
            {
                "studentId": 1,
                "ranges": 1,
                "heatmap": 1,
                "studyActivity": 1,
                "createdAt": 1,
                "updatedAt": 1,
                "__v": 1,
            },
        )
        if document is None:
            return None
        document["_id"] = str(document["_id"])
        return StudentAnalyticsSnapshot.model_validate(document)

    async def upsert_by_student_email(
        self,
        email: str,
        ranges: dict,
        heatmap: dict | None = None,
    ) -> StudentAnalyticsSnapshot | None:
        update_payload: dict = {"ranges": ranges}
        if heatmap is not None:
            update_payload["heatmap"] = heatmap
        document = await self.snapshots.find_one_and_update(
            {"studentId": email},
            {"$set": update_payload},
            return_document=True,
        )
        if document is None:
            return None
        document["_id"] = str(document["_id"])
        return StudentAnalyticsSnapshot.model_validate(document)
