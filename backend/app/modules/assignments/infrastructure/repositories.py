from collections.abc import AsyncIterator
from datetime import UTC, datetime
from hashlib import sha256
from json import dumps
from typing import Any
from uuid import uuid4

from bson import ObjectId
from pymongo import UpdateOne
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import BulkWriteError, DuplicateKeyError

from app.modules.assignments.application.dtos import LegacyClassroomTaskAttemptDTO
from app.modules.assignments.application.interfaces import (
    IAssignmentRepository,
    IDailyTaskUnitRepository,
)
from app.modules.assignments.application.unit_progress import StudentUnitProgress
from app.modules.assignments.domain.entities import (
    Assignment,
    AssignmentStatus,
    AssignmentType,
    DailyTaskUnit,
)


def _to_object_id_or_str(val: str) -> Any:
    try:
        return ObjectId(val)
    except Exception:
        return val


def _encode_attempt_value(value: Any) -> Any:
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, datetime):
        utc = value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)
        return utc.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    if isinstance(value, dict):
        return {key: _encode_attempt_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_encode_attempt_value(item) for item in value]
    return value


class PyMongoStudentUnitProgressRepository:
    def __init__(self, db: AsyncDatabase):
        self.collection = db["student_unit_progress"]

    async def summarize_directory_units(self, student_ids: list[str]) -> list[dict[str, Any]]:
        ids = [*student_ids, *map(_to_object_id_or_str, student_ids)]
        cursor = await self.collection.aggregate(
            [
                {"$match": {"studentUserId": {"$in": ids}}},
                {
                    "$group": {
                        "_id": {"$toString": "$studentUserId"},
                        "completedUnitsCount": {
                            "$sum": {"$cond": [{"$eq": ["$status", "completed"]}, 1, 0]}
                        },
                        "unitAttemptsCount": {"$sum": "$attemptsCount"},
                        "lastUnitActivityAt": {"$max": "$lastAttemptAt"},
                        "lastCompletedAt": {"$max": "$completedAt"},
                    }
                },
            ]
        )
        return await cursor.to_list()

    async def save_daily_progress(
        self, student_id: str, email: str, progress: list[dict[str, Any]], attempt_count: int
    ) -> None:
        current_attempt_count = {"$ifNull": ["$materializedAttemptCount", -1]}
        timestamps = {"createdAt": {"$ifNull": ["$createdAt", "$$NOW"]}, "updatedAt": "$$NOW"}

        def update(document: dict[str, Any], *, upsert: bool) -> UpdateOne:
            fields = {**document, "studentEmail": email, "materializedAttemptCount": attempt_count}
            replacement = {"$mergeObjects": ["$$ROOT", {"$literal": fields}, timestamps]}
            return UpdateOne(
                {"studentUserId": student_id, "unitId": document["unitId"]},
                [
                    {
                        "$replaceWith": {
                            "$cond": [
                                {"$lte": [current_attempt_count, attempt_count]},
                                replacement,
                                "$$ROOT",
                            ]
                        }
                    }
                ],
                upsert=upsert,
            )

        if not progress:
            return
        try:
            await self.collection.bulk_write(
                [update(unit, upsert=True) for unit in progress], ordered=False
            )
        except BulkWriteError as exc:
            errors = exc.details.get("writeErrors", [])
            if (
                not errors
                or exc.details.get("writeConcernErrors")
                or any(error["code"] != 11000 for error in errors)
            ):
                raise
            # Another request inserted these unit rows. Apply the same freshness check on retry.
            await self.collection.bulk_write(
                [update(progress[error["index"]], upsert=False) for error in errors], ordered=False
            )

    async def list_for_student(self, student_id: str) -> list[StudentUnitProgress]:
        cursor = self.collection.find(
            {"studentUserId": {"$in": [student_id, _to_object_id_or_str(student_id)]}}
        ).sort([("unitOrder", 1), ("updatedAt", -1)])
        units = []
        async for document in cursor:
            document["_id"] = str(document["_id"])
            document["studentUserId"] = str(document["studentUserId"])
            units.append(StudentUnitProgress.model_validate(document))
        return units

    async def list_homework_progress(
        self, student_ids: list[str], unit_ids: list[str]
    ) -> list[dict[str, Any]]:
        return await self.collection.find(
            {
                "studentUserId": {"$in": [*student_ids, *map(_to_object_id_or_str, student_ids)]},
                "unitId": {"$in": [*unit_ids, *map(_to_object_id_or_str, unit_ids)]},
            },
            {
                "studentUserId": 1,
                "unitId": 1,
                "status": 1,
                "calendarEligible": 1,
                "attempts": 1,
                "attemptsCount": 1,
                "latestBand": 1,
                "completedTaskRefs": 1,
                "latestTimeSpentSeconds": 1,
                "lastAttemptAt": 1,
            },
        ).to_list()


class PyMongoStudentTaskAttemptRepository:
    _summary_fields = (
        "attemptCategory",
        "sourceType",
        "status",
        "unitId",
        "unitTitle",
        "unitOrder",
        "unitTaskOrder",
        "unitTaskRef",
        "taskType",
        "taskRefId",
        "taskLabel",
        "attemptNumber",
        "submitReason",
        "forceReason",
        "isAutoSubmitted",
        "submittedAt",
        "createdAt",
        "totalTimeSpentSeconds",
        "score",
    )
    _result_link_fields = (
        "sourceRefs.writingTask1AnalysisId",
        "sourceRefs.writingTask2AnalysisId",
        "payload.analysis.id",
        "payload.submission.analysisId",
        "payload.analysisId",
    )

    _review_fields = (
        "payload.route",
        "payload.navigation.to",
        "payload.practiceKey",
        "payload.submission.practiceKey",
        "payload.submission.partNumber",
        "payload.evaluation",
        "payload.submission.evaluation",
        "payload.passageTiming",
        "payload.submission.passageTiming",
        "payload.blockResults",
        "payload.submission.blockResults",
    )

    def __init__(self, db: AsyncDatabase):
        self.collection = db["student_task_attempts"]

    async def list_analytics_attempts(
        self, student_id: str, start: datetime | None, end: datetime
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {
            "studentUserId": {"$in": [student_id, _to_object_id_or_str(student_id)]},
            "status": "completed",
        }
        if start is not None:
            query["submittedAt"] = {"$gte": start, "$lte": end}
        fields = [
            "submittedAt",
            "createdAt",
            "taskType",
            "taskRefId",
            "taskLabel",
            "sourceType",
            "unitId",
            "attemptCategory",
            "attemptNumber",
            "score",
            "payload.blockType",
            "payload.questionFamily",
        ]
        item_fields = ("section", "blockType", "questionFamily", "blockTitle", "questionType")
        block_fields = (*item_fields, "totalQuestions", "correctCount")
        for path in ("payload", "payload.submission"):
            fields.extend(f"{path}.evaluation.incorrectItems.{field}" for field in item_fields)
            for prefix in (path, f"{path}.evaluation"):
                fields.extend(f"{prefix}.blockResults.{field}" for field in block_fields)
        for prefix in ("payload", "payload.analysis"):
            fields.extend(
                f"{prefix}.diagnosis.{field}"
                for field in ("coherenceIssues", "lexicalIssues", "grammarIssues")
            )
            fields.append(f"{prefix}.criteriaScores")
        cursor = self.collection.find(query, dict.fromkeys(fields, 1)).sort(
            [("submittedAt", 1), ("createdAt", 1), ("_id", 1)]
        )
        return await cursor.to_list()

    async def summarize_directory_attempts(self, student_ids: list[str]) -> list[dict[str, Any]]:
        ids = [*student_ids, *map(_to_object_id_or_str, student_ids)]
        cursor = await self.collection.aggregate(
            [
                {"$match": {"studentUserId": {"$in": ids}, "status": "completed"}},
                {
                    "$group": {
                        "_id": {"$toString": "$studentUserId"},
                        "attemptsCount": {"$sum": 1},
                        "scoredAttemptsCount": {
                            "$sum": {"$cond": [{"$isNumber": "$score.band"}, 1, 0]}
                        },
                        "averageScore": {"$avg": "$score.band"},
                        "lastAttemptAt": {"$max": "$submittedAt"},
                        "totalTimeSpentSeconds": {"$sum": "$totalTimeSpentSeconds"},
                    }
                },
            ]
        )
        return await cursor.to_list()

    async def list_directory_weakness_inputs(self, student_ids: list[str]) -> list[dict[str, Any]]:
        ids = [*student_ids, *map(_to_object_id_or_str, student_ids)]
        cursor = (
            self.collection.find(
                {"studentUserId": {"$in": ids}, "status": "completed"},
                {
                    "studentUserId": 1,
                    "taskType": 1,
                    "taskLabel": 1,
                    "sourceType": 1,
                    "score.incorrectCount": 1,
                    "payload.evaluation.incorrectItems": 1,
                    "payload.evaluation.blockResults": 1,
                    "payload.submission.evaluation.incorrectItems": 1,
                    "payload.submission.evaluation.blockResults": 1,
                    "payload.blockResults": 1,
                    "payload.blockType": 1,
                    "payload.questionFamily": 1,
                },
            )
            .sort([("submittedAt", -1), ("_id", -1)])
            .limit(max(1000, len(student_ids) * 80))
        )
        return await cursor.to_list()

    def _find(
        self,
        student_id: str,
        filters: dict[str, str],
        fields: tuple[str, ...],
        *,
        include_bson_id: bool = False,
    ):
        owner = (
            {"$in": [student_id, _to_object_id_or_str(student_id)]}
            if include_bson_id
            else student_id
        )
        return self.collection.find(
            {**filters, "studentUserId": owner}, dict.fromkeys(fields, 1)
        ).sort([("submittedAt", -1), ("createdAt", -1), ("_id", -1)])

    async def list_completed_daily_attempts(self, student_id: str) -> list[dict[str, Any]]:
        cursor = self.collection.find(
            {"studentUserId": student_id, "attemptCategory": "daily", "status": "completed"},
            {
                "taskType": 1,
                "taskRefId": 1,
                "submittedAt": 1,
                "createdAt": 1,
                "score": 1,
                "totalTimeSpentSeconds": 1,
            },
        ).sort([("submittedAt", 1), ("createdAt", 1), ("_id", 1)])
        return await cursor.to_list()

    @staticmethod
    def _request_attempt_id(student_id: str, key: str) -> ObjectId:
        data = dumps([student_id, key]).encode()
        return ObjectId(sha256(b"task-attempt-request:" + data).digest()[:12])

    async def find_attempt_request(self, student_id: str, key: str) -> dict[str, Any] | None:
        return await self.collection.find_one(
            {"_id": self._request_attempt_id(student_id, key), "studentUserId": student_id}
        )

    async def save_general_attempt(
        self, attempt: dict[str, Any], key: str | None, fingerprint: str
    ) -> dict[str, Any]:
        student_id = attempt["studentUserId"]
        identifier = self._request_attempt_id(student_id, key) if key else ObjectId()
        if key:
            attempt = {**attempt, "requestFingerprint": fingerprint}
        return await self._insert_next_attempt(attempt, identifier)

    async def _insert_next_attempt(
        self, attempt: dict[str, Any], identifier: ObjectId
    ) -> dict[str, Any]:
        task = {
            key: attempt[key]
            for key in ("studentUserId", "attemptCategory", "taskType", "taskRefId")
        }
        for retry in range(12):
            previous = await self.collection.find_one(
                task, {"attemptNumber": 1}, sort=[("attemptNumber", -1)]
            )
            number = int(previous.get("attemptNumber") or 0) + 1 if previous else 1
            document = {
                **attempt,
                "_id": identifier,
                "attemptNumber": number,
                "pythonSequence": True,
            }
            try:
                await self.collection.insert_one(document)
            except DuplicateKeyError:
                existing = await self.collection.find_one(
                    {"_id": identifier, "studentUserId": task["studentUserId"]}
                )
                if existing:
                    return existing
                if retry == 11:
                    raise
            else:
                return document
        raise RuntimeError("Could not allocate the next task attempt number.")

    async def save_daily_completion(self, attempt: dict[str, Any]) -> dict[str, Any]:
        task = {
            key: attempt[key]
            for key in ("studentUserId", "attemptCategory", "taskType", "taskRefId")
        }
        identity = dumps([task[key] for key in ("studentUserId", "taskType", "taskRefId")]).encode()
        marker_id = ObjectId(sha256(b"daily-task-completion:" + identity).digest()[:12])
        marker = {"_id": marker_id, **task}
        existing = await self.collection.find_one(marker)
        if existing:
            return existing
        existing = await self.collection.find_one(
            {**task, "status": "completed"},
            sort=[("submittedAt", -1), ("createdAt", -1), ("_id", -1)],
        )
        if existing:
            return existing

        return await self._insert_next_attempt(attempt, marker_id)

    async def list_classroom_task_attempts(
        self, student_id: str
    ) -> list[LegacyClassroomTaskAttemptDTO]:
        fields = self._summary_fields + (
            "studentUserId",
            "studentEmail",
            "unitBreakdown",
            "payload",
            "sourceRefs",
            "updatedAt",
            "__v",
        )
        cursor = (
            self.collection.find(
                {
                    "studentUserId": {"$in": [student_id, _to_object_id_or_str(student_id)]},
                    "status": "completed",
                },
                dict.fromkeys(fields, 1),
            )
            .sort([("submittedAt", -1), ("createdAt", -1)])
            .limit(120)
        )
        async with cursor:
            return [
                LegacyClassroomTaskAttemptDTO.model_validate(_encode_attempt_value(document))
                async for document in cursor
            ]

    async def list_teacher_attempt_rows(self, student_id: str) -> list[dict[str, Any]]:
        cursor = self._find(
            student_id, {"status": "completed"}, self._summary_fields, include_bson_id=True
        ).limit(100)
        return await cursor.to_list()

    async def get_teacher_attempt_record(
        self, student_id: str, attempt_id: str
    ) -> dict[str, Any] | None:
        fields = self._summary_fields + (
            "studentUserId",
            "updatedAt",
            "__v",
            "payload.evaluation",
            "payload.submission.evaluation",
            "payload.answerItems",
            "payload.submission.answerItems",
            "payload.text",
            "payload.essayText",
            "payload.submission.text",
            "payload.practiceKey",
            "payload.submission.practiceKey",
            "payload.submission.partNumber",
        )
        document = await self.collection.find_one(
            {
                "_id": {"$in": [attempt_id, _to_object_id_or_str(attempt_id)]},
                "studentUserId": {"$in": [student_id, _to_object_id_or_str(student_id)]},
            },
            dict.fromkeys(fields, 1),
        )
        return _encode_attempt_value(document) if document else None

    async def list_homework_attempts(
        self, student_ids: list[str], unit_ids: list[str]
    ) -> list[dict[str, Any]]:
        return await self.collection.find(
            {
                "studentUserId": {"$in": [*student_ids, *map(_to_object_id_or_str, student_ids)]},
                "unitId": {"$in": [*unit_ids, *map(_to_object_id_or_str, unit_ids)]},
                "status": "completed",
            },
            {
                "studentUserId": 1,
                "unitId": 1,
                "taskType": 1,
                "taskRefId": 1,
                "submittedAt": 1,
                "createdAt": 1,
                "score.band": 1,
                "totalTimeSpentSeconds": 1,
                "submitReason": 1,
                "isAutoSubmitted": 1,
                "payload": 1,
                "sourceRefs": 1,
            },
        ).to_list()

    async def iter_completed(self, student_id: str) -> AsyncIterator[dict[str, Any]]:
        fields = (
            self._summary_fields
            + self._result_link_fields
            + (
                "payload.practiceKey",
                "payload.submission.practiceKey",
            )
        )
        async with self._find(student_id, {"status": "completed"}, fields) as cursor:
            async for record in cursor:
                yield record

    async def iter_completed_for_task(
        self, student_id: str, task_type: str, task_ref_id: str
    ) -> AsyncIterator[dict[str, Any]]:
        filters = {"status": "completed", "taskType": task_type, "taskRefId": task_ref_id}
        fields = self._summary_fields + self._result_link_fields + self._review_fields
        async with self._find(student_id, filters, fields) as cursor:
            async for record in cursor:
                yield record

    async def iter_results_center_records(
        self, student_id: str, *, task: tuple[str, str] | None = None
    ) -> AsyncIterator[dict[str, Any]]:
        fields = (
            self._summary_fields
            + self._review_fields
            + tuple(field for field in self._result_link_fields if field.startswith("payload."))
            + (
                "sourceRefs",
                "payload.submission.wordsCount",
                "payload.analysis.summary",
                "payload.analysis.diagnosis",
                "payload.analysis.status",
            )
        )
        filters = {"status": "completed"}
        if task is not None:
            filters.update(taskType=task[0], taskRefId=task[1])
        async with self._find(student_id, filters, fields, include_bson_id=True) as cursor:
            async for record in cursor:
                yield record

    async def count(self, student_id: str, filters: dict[str, str]) -> int:
        return await self.collection.count_documents({**filters, "studentUserId": student_id})

    async def list_additional_completions(
        self, student_id: str, task_type: str, task_refs: list[str]
    ) -> list[dict[str, Any]]:
        cursor = self.collection.find(
            {
                "studentUserId": student_id,
                "taskType": task_type,
                "taskRefId": {"$in": task_refs},
                "attemptCategory": "additional",
                "status": "completed",
            },
            {
                "taskRefId": 1,
                "sourceType": 1,
                "submittedAt": 1,
                "createdAt": 1,
                "attemptNumber": 1,
                "score.band": 1,
                "payload.practiceKey": 1,
                "payload.submission.practiceKey": 1,
            },
        ).sort([("submittedAt", 1), ("createdAt", 1), ("_id", 1)])
        return await cursor.to_list()

    async def list_page(
        self,
        student_id: str,
        filters: dict[str, str],
        *,
        offset: int,
        limit: int,
        include_result_links: bool = False,
    ) -> list[dict[str, Any]]:
        fields = self._summary_fields
        if include_result_links:
            fields += self._result_link_fields
        cursor = self._find(student_id, filters, fields).skip(offset).limit(limit)
        return await cursor.to_list(length=limit)


class PyMongoAssignmentRepository(IAssignmentRepository):
    def __init__(self, db: AsyncDatabase):
        self.collection = db["classroom_assignments"]

    def _doc_to_entity(self, doc: dict[str, Any]) -> Assignment:
        return Assignment(
            id=str(doc.get("_id", "")),
            classroom_id=str(doc.get("classId", "")),
            teacher_id=str(doc.get("teacherId", "")),
            organization_id=str(doc.get("organizationId")) if doc.get("organizationId") else None,
            title=str(doc.get("title", "")),
            instructions=str(doc.get("instructions", "")),
            assignment_type=str(doc.get("assignmentType", AssignmentType.GENERAL.value)),
            content_ref_id=str(doc.get("contentRefId")) if doc.get("contentRefId") else None,
            due_at=doc.get("dueAt"),
            status=str(doc.get("status", AssignmentStatus.PUBLISHED.value)),
            created_at=doc.get("createdAt") or datetime.now(UTC),
            updated_at=doc.get("updatedAt") or datetime.now(UTC),
        )

    async def create(self, assignment: Assignment) -> Assignment:
        cid = _to_object_id_or_str(assignment.classroom_id)
        oid = (
            _to_object_id_or_str(assignment.organization_id) if assignment.organization_id else None
        )
        doc = {
            "classId": cid,
            "teacherId": assignment.teacher_id,
            "organizationId": oid,
            "title": assignment.title,
            "instructions": assignment.instructions,
            "assignmentType": assignment.assignment_type,
            "contentRefId": assignment.content_ref_id,
            "dueAt": assignment.due_at,
            "status": assignment.status,
            "createdAt": assignment.created_at,
            "updatedAt": assignment.updated_at,
        }
        res = await self.collection.insert_one(doc)
        assignment.id = str(res.inserted_id)
        return assignment

    async def get_by_id(self, assignment_id: str) -> Assignment | None:
        aid = _to_object_id_or_str(assignment_id)
        doc = await self.collection.find_one({"_id": aid})
        return self._doc_to_entity(doc) if doc else None

    async def list_by_classroom(
        self, classroom_id: str, status: str | None = None
    ) -> list[Assignment]:
        cid = _to_object_id_or_str(classroom_id)
        query: dict[str, Any] = {"$or": [{"classId": cid}, {"classId": str(classroom_id)}]}
        if status:
            query["status"] = status
        cursor = self.collection.find(query).sort("createdAt", -1)
        docs = await cursor.to_list(length=200)
        return [self._doc_to_entity(d) for d in docs]

    async def list_by_classrooms(
        self, classroom_ids: list[str], status: str | None = "published"
    ) -> list[Assignment]:
        if not classroom_ids:
            return []
        cids = [_to_object_id_or_str(c) for c in classroom_ids] + classroom_ids
        query: dict[str, Any] = {"classId": {"$in": cids}}
        if status:
            query["status"] = status
        cursor = self.collection.find(query).sort("dueAt", 1)
        docs = await cursor.to_list(length=300)
        return [self._doc_to_entity(d) for d in docs]

    async def update(self, assignment: Assignment) -> Assignment:
        aid = _to_object_id_or_str(assignment.id)
        doc = {
            "title": assignment.title,
            "instructions": assignment.instructions,
            "dueAt": assignment.due_at,
            "status": assignment.status,
            "updatedAt": datetime.now(UTC),
        }
        await self.collection.update_one({"_id": aid}, {"$set": doc})
        return assignment


class PyMongoDailyTaskUnitRepository(IDailyTaskUnitRepository):
    def __init__(self, db: AsyncDatabase):
        self.collection = db["daily_task_units"]

    async def list_admin_units(self) -> list[dict[str, Any]]:
        cursor = self.collection.find(
            {}, {"title": 1, "order": 1, "status": 1, "tasks": 1, "createdAt": 1, "updatedAt": 1}
        ).sort([("order", 1), ("createdAt", 1), ("_id", 1)])
        return await cursor.to_list()

    async def create_unit(self, unit_doc: dict[str, Any]) -> dict[str, Any]:
        now = datetime.now(UTC)
        payload = {
            "_id": unit_doc.get("_id") or unit_doc.get("unitId") or str(uuid4()),
            "title": str(unit_doc.get("title") or "").strip(),
            "order": int(unit_doc.get("order") or 0),
            "status": str(unit_doc.get("status") or "draft"),
            "tasks": list(unit_doc.get("tasks") or []),
            "createdAt": now,
            "updatedAt": now,
        }
        await self.collection.insert_one(payload)
        return payload

    async def update_unit(self, unit_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        allowed: dict[str, Any] = {"updatedAt": datetime.now(UTC)}
        for key in ("title", "order", "status", "tasks"):
            if key in updates:
                allowed[key] = updates[key]
        return await self.collection.find_one_and_update(
            {"_id": unit_id},
            {"$set": allowed},
            return_document=True,
        )

    async def delete_unit(self, unit_id: str) -> bool:
        result = await self.collection.delete_one({"_id": unit_id})
        return result.deleted_count > 0

    async def list_published_curriculum(self) -> list[DailyTaskUnit]:
        cursor = self.collection.find({"status": "published"}).sort(
            [("order", 1), ("createdAt", 1), ("_id", 1)]
        )
        return [self._doc_to_entity(document) async for document in cursor]

    def _doc_to_entity(self, doc: dict[str, Any]) -> DailyTaskUnit:
        return DailyTaskUnit(
            id=str(doc.get("_id", "")),
            title=str(doc.get("title", "")),
            order=int(doc.get("order", 1)),
            status=str(doc.get("status", "draft")),
            tasks=doc.get("tasks", []),
            created_at=doc.get("createdAt") or datetime.now(UTC),
            updated_at=doc.get("updatedAt") or datetime.now(UTC),
        )

    async def list_units(self, status: str | None = None) -> list[DailyTaskUnit]:
        query: dict[str, Any] = {}
        if status:
            query["status"] = status
        cursor = self.collection.find(query).sort("order", 1)
        docs = await cursor.to_list(length=100)
        return [self._doc_to_entity(d) for d in docs]

    async def get_unit_by_id(self, unit_id: str) -> DailyTaskUnit | None:
        uid = _to_object_id_or_str(unit_id)
        doc = await self.collection.find_one({"_id": uid})
        return self._doc_to_entity(doc) if doc else None
