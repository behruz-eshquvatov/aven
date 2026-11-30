import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from bson import ObjectId
from pymongo import ASCENDING, DESCENDING, ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase

from app.modules.writing.application.interfaces import (
    IEvaluationJobRepository,
    ITeacherReviewRepository,
    IWritingEvaluationResultRepository,
    IWritingSubmissionRepository,
)
from app.modules.writing.domain.entities import (
    CriteriaFeedback,
    CriteriaScores,
    DetectionItem,
    DiagnosisDetail,
    EvaluationJob,
    EvaluationJobStatus,
    SubmissionSource,
    TeacherReview,
    VisualAsset,
    WritingEvaluationResult,
    WritingSubmission,
    WritingTaskType,
)
from app.modules.writing.domain.exceptions import WritingDomainException


class PyMongoLegacyWritingAnalysisRepository:
    _collections = {
        WritingTaskType.TASK_1: "writing_task1_analyses",
        WritingTaskType.TASK_2: "writing_task2_analyses",
    }

    def __init__(self, db: AsyncDatabase):
        self.db = db

    async def list_directory_weakness_inputs(
        self, task_type: WritingTaskType, student_ids: list[str]
    ) -> list[dict[str, Any]]:
        ids = [
            *student_ids,
            *(ObjectId(value) for value in student_ids if ObjectId.is_valid(value)),
        ]
        cursor = (
            self.db[self._collections[task_type]]
            .find(
                {"studentUserId": {"$in": ids}, "status": "completed"},
                {
                    "studentUserId": 1,
                    "weaknesses": 1,
                    "diagnosis.taskIssues": 1,
                    "diagnosis.coherenceIssues": 1,
                    "diagnosis.lexicalIssues": 1,
                    "diagnosis.grammarIssues": 1,
                    "criteriaScores": 1,
                },
            )
            .sort([("submittedAt", -1), ("_id", -1)])
            .limit(max(500, len(student_ids) * 30))
        )
        return await cursor.to_list()

    async def get_for_student(
        self,
        task_type: WritingTaskType,
        analysis_id: str,
        student_id: str,
        student_email: str,
        *,
        task_ref: str | None = None,
    ) -> dict[str, Any] | None:
        collection_name = self._collections[task_type]
        identifiers: list[str | ObjectId] = [analysis_id]
        if ObjectId.is_valid(analysis_id):
            identifiers.append(ObjectId(analysis_id))
        owners: list[dict[str, Any]] = [{"studentUserId": student_id}]
        if student_email:
            owners.append(
                {"studentUserId": {"$in": ["", None]}, "studentEmail": student_email.lower()}
            )
        query = {"_id": {"$in": identifiers}, "$or": owners}
        if task_ref is not None:
            query.update({"taskRefId": task_ref, "status": "completed"})
        return await self.db[collection_name].find_one(
            query,
            {
                "status": 1,
                "overallBand": 1,
                "summary": 1,
                "diagnosis": 1,
                "criteriaScores": 1,
                "wordsCount": 1,
                "timeSpentSeconds": 1,
                "submittedAt": 1,
                "failureReason": 1,
            },
        )

    async def list_risk_signals(
        self, task_type: WritingTaskType, ids: set[str], students: dict[str, str]
    ) -> list[dict[str, Any]]:
        identifiers = [*ids, *(ObjectId(value) for value in ids if ObjectId.is_valid(value))]
        owners = [*students, *(ObjectId(value) for value in students if ObjectId.is_valid(value))]
        emails = [email.strip().lower() for email in students.values() if email.strip()]
        return (
            await self.db[self._collections[task_type]]
            .find(
                {
                    "_id": {"$in": identifiers},
                    "$or": [
                        {"studentUserId": {"$in": owners}},
                        {"studentUserId": {"$in": ["", None]}, "studentEmail": {"$in": emails}},
                    ],
                },
                {
                    "studentUserId": 1,
                    "studentEmail": 1,
                    "summary": 1,
                    "weaknesses": 1,
                    "suggestions": 1,
                    "diagnosis.taskIssues": 1,
                    "detections.issue": 1,
                    "detections.label": 1,
                },
            )
            .to_list()
        )


class PyMongoWritingSubmissionRepository(IWritingSubmissionRepository):
    """MongoDB repository for immutable writing submissions."""

    def __init__(self, db: AsyncDatabase):
        self.collection = db["writing_submissions"]

    async def ensure_indexes(self) -> None:
        await self.collection.create_index(
            [("student_id", ASCENDING), ("task_ref_id", ASCENDING), ("submitted_at", DESCENDING)],
            name="student_task_submission_idx",
        )
        await self.collection.create_index(
            [("organization_id", ASCENDING), ("submitted_at", DESCENDING)],
            name="org_submission_idx",
        )
        await self.collection.create_index(
            [("student_id", ASCENDING), ("task_ref_id", ASCENDING), ("attempt_number", ASCENDING)],
            unique=True,
            name="student_task_attempt_unique_idx",
        )

    def _to_entity(self, doc: dict[str, Any]) -> WritingSubmission:
        visual_data = doc.get("visual_asset")
        visual_asset = VisualAsset(**visual_data) if visual_data else None

        return WritingSubmission(
            id=str(doc["_id"]),
            student_id=str(doc.get("student_id", "")),
            student_email=str(doc.get("student_email", "")),
            organization_id=doc.get("organization_id"),
            task_type=WritingTaskType(doc.get("task_type", WritingTaskType.TASK_1.value)),
            task_ref_id=str(doc.get("task_ref_id", "")),
            task_label=str(doc.get("task_label", "")),
            question=str(doc.get("question", "")),
            question_topic=str(doc.get("question_topic", "")),
            question_meta=doc.get("question_meta", []),
            visual_asset=visual_asset,
            essay_text=str(doc.get("essay_text", "")),
            words_count=int(doc.get("words_count", 0)),
            duration_seconds=int(doc.get("duration_seconds", 0)),
            remaining_seconds_at_submit=int(doc.get("remaining_seconds_at_submit", 0)),
            time_spent_seconds=int(doc.get("time_spent_seconds", 0)),
            source=SubmissionSource(doc.get("source", SubmissionSource.MANUAL.value)),
            attempt_category=str(doc.get("attempt_category", "")),
            source_type=str(doc.get("source_type", "")),
            attempt_number=int(doc.get("attempt_number", 1)),
            submitted_at=doc.get("submitted_at", datetime.now(UTC)),
            created_at=doc.get("created_at", datetime.now(UTC)),
            updated_at=doc.get("updated_at", datetime.now(UTC)),
        )

    async def create(self, submission: WritingSubmission) -> WritingSubmission:
        doc = submission.model_dump()
        doc["_id"] = submission.id
        doc["task_type"] = submission.task_type.value
        doc["source"] = submission.source.value
        await self.collection.insert_one(doc)
        return submission

    async def get_by_id(self, submission_id: str) -> WritingSubmission | None:
        doc = await self.collection.find_one({"_id": submission_id})
        return self._to_entity(doc) if doc else None

    async def list_by_student(
        self, student_id: str, limit: int = 50, skip: int = 0
    ) -> list[WritingSubmission]:
        cursor = (
            self.collection.find({"student_id": student_id})
            .sort([("submitted_at", DESCENDING)])
            .skip(skip)
            .limit(limit)
        )
        return [self._to_entity(doc) async for doc in cursor]

    async def list_by_organization(
        self, organization_id: str, limit: int = 50, skip: int = 0
    ) -> list[WritingSubmission]:
        cursor = (
            self.collection.find({"organization_id": organization_id})
            .sort([("submitted_at", DESCENDING)])
            .skip(skip)
            .limit(limit)
        )
        return [self._to_entity(doc) async for doc in cursor]

    async def count_attempts(self, student_id: str, task_ref_id: str) -> int:
        return await self.collection.count_documents(
            {"student_id": student_id, "task_ref_id": task_ref_id}
        )

    async def delete_by_id(self, submission_id: str) -> bool:
        res = await self.collection.delete_one({"_id": submission_id})
        return res.deleted_count > 0

    async def list_unlinked_submissions(
        self, older_than_seconds: int = 300, limit: int = 50
    ) -> list[WritingSubmission]:
        """
        Identify submissions created more than older_than_seconds ago that lack
        an associated evaluation job in writing_evaluation_jobs.
        Uses a $lookup against writing_evaluation_jobs to filter out submissions that already have a job.
        """
        threshold = datetime.now(UTC) - timedelta(seconds=older_than_seconds)
        pipeline = [
            {"$match": {"created_at": {"$lt": threshold}}},
            {
                "$lookup": {
                    "from": "writing_evaluation_jobs",
                    "localField": "_id",
                    "foreignField": "submission_id",
                    "as": "jobs",
                }
            },
            {"$match": {"jobs": {"$size": 0}}},
            {"$sort": {"created_at": ASCENDING}},
            {"$limit": limit},
        ]
        cursor = await self.collection.aggregate(pipeline)
        return [self._to_entity(doc) async for doc in cursor]


class PyMongoEvaluationJobRepository(IEvaluationJobRepository):
    """MongoDB repository for tracking asynchronous evaluation jobs."""

    def __init__(self, db: AsyncDatabase):
        self.collection = db["writing_evaluation_jobs"]

    async def ensure_indexes(self) -> None:
        await self.collection.create_index(
            [("idempotency_key", ASCENDING)],
            unique=True,
            name="job_idempotency_unique_idx",
        )
        await self.collection.create_index(
            [("submission_id", ASCENDING)],
            name="job_submission_idx",
        )
        await self.collection.create_index(
            [("status", ASCENDING), ("created_at", ASCENDING)],
            name="job_status_queue_idx",
        )
        await self.collection.create_index(
            [("status", ASCENDING), ("updated_at", DESCENDING)],
            name="job_status_updated_idx",
        )

    def _to_entity(self, doc: dict[str, Any]) -> EvaluationJob:
        return EvaluationJob(
            id=str(doc["_id"]),
            submission_id=str(doc.get("submission_id", "")),
            student_id=str(doc.get("student_id", "")),
            organization_id=doc.get("organization_id"),
            status=EvaluationJobStatus(doc.get("status", EvaluationJobStatus.PENDING.value)),
            attempt_count=int(doc.get("attempt_count", 0)),
            max_attempts=int(doc.get("max_attempts", 3)),
            idempotency_key=str(doc.get("idempotency_key", "")),
            provider_name=str(doc.get("provider_name", "")),
            model_name=str(doc.get("model_name", "")),
            worker_id=doc.get("worker_id"),
            lease_token=doc.get("lease_token"),
            lease_version=int(doc.get("lease_version", 0)),
            lease_expires_at=doc.get("lease_expires_at"),
            evaluation_result_id=doc.get("evaluation_result_id"),
            durable_result_payload=doc.get("durable_result_payload"),
            error_message=doc.get("error_message"),
            locked_at=doc.get("locked_at"),
            completed_at=doc.get("completed_at"),
            created_at=doc.get("created_at", datetime.now(UTC)),
            updated_at=doc.get("updated_at", datetime.now(UTC)),
        )

    async def create(self, job: EvaluationJob) -> EvaluationJob:
        doc = job.model_dump()
        doc["_id"] = job.id
        doc["status"] = job.status.value
        await self.collection.insert_one(doc)
        return job

    async def get_by_id(self, job_id: str) -> EvaluationJob | None:
        doc = await self.collection.find_one({"_id": job_id})
        return self._to_entity(doc) if doc else None

    async def get_by_submission_id(self, submission_id: str) -> EvaluationJob | None:
        doc = await self.collection.find_one({"submission_id": submission_id})
        return self._to_entity(doc) if doc else None

    async def get_by_idempotency_key(self, idempotency_key: str) -> EvaluationJob | None:
        doc = await self.collection.find_one({"idempotency_key": idempotency_key})
        return self._to_entity(doc) if doc else None

    async def update(self, job: EvaluationJob) -> EvaluationJob:
        doc = job.model_dump()
        doc.pop("_id", None)
        doc["status"] = job.status.value
        await self.collection.update_one({"_id": job.id}, {"$set": doc})
        return job

    async def update_with_fencing(self, job: EvaluationJob, expected_lease_token: str) -> bool:
        """
        Atomically update job only if worker still owns the valid lease token.
        Returns True if updated successfully, False if lease was lost/superseded.
        """
        doc = job.model_dump()
        doc.pop("_id", None)
        doc["status"] = job.status.value
        res = await self.collection.update_one(
            {"_id": job.id, "lease_token": expected_lease_token},
            {"$set": doc},
        )
        return res.matched_count > 0

    async def renew_lease(
        self, job_id: str, lease_token: str, extension_seconds: int = 300
    ) -> bool:
        """
        Atomically renew an active lease for an ongoing long evaluation job.
        Returns True if renewed, False if lease token is invalid or expired/superseded.
        """
        now = datetime.now(UTC)
        new_expires_at = now + timedelta(seconds=extension_seconds)
        res = await self.collection.update_one(
            {
                "_id": job_id,
                "lease_token": lease_token,
                "status": EvaluationJobStatus.PROCESSING.value,
                "lease_expires_at": {"$gt": now},
            },
            {
                "$set": {
                    "lease_expires_at": new_expires_at,
                    "updated_at": now,
                }
            },
        )
        return res.matched_count > 0

    async def list_pending(self, limit: int = 10) -> list[EvaluationJob]:
        cursor = (
            self.collection.find({"status": EvaluationJobStatus.PENDING.value})
            .sort([("created_at", ASCENDING)])
            .limit(limit)
        )
        return [self._to_entity(doc) async for doc in cursor]

    async def claim_job(
        self, job_id: str, worker_id: str, lock_timeout_seconds: int = 300
    ) -> EvaluationJob | None:
        """
        Atomically claim a job for evaluation using find_one_and_update with fencing.

        Claims if:
        1. Status is PENDING, OR
        2. Status is PROCESSING but lease_expires_at (or locked_at) is in the past.
        """
        now = datetime.now(UTC)
        stale_threshold = now - timedelta(seconds=lock_timeout_seconds)
        new_lease_token = f"lease_{uuid.uuid4().hex[:16]}"
        lease_expires_at = now + timedelta(seconds=lock_timeout_seconds)

        query = {
            "_id": job_id,
            "$or": [
                {"status": EvaluationJobStatus.PENDING.value},
                {
                    "status": EvaluationJobStatus.PROCESSING.value,
                    "$or": [
                        {"lease_expires_at": {"$lt": now}},
                        {"locked_at": {"$lt": stale_threshold}},
                    ],
                },
            ],
        }
        update = {
            "$set": {
                "status": EvaluationJobStatus.PROCESSING.value,
                "locked_at": now,
                "worker_id": worker_id,
                "lease_token": new_lease_token,
                "lease_expires_at": lease_expires_at,
                "updated_at": now,
            },
            "$inc": {"attempt_count": 1, "lease_version": 1},
        }
        doc = await self.collection.find_one_and_update(
            query, update, return_document=ReturnDocument.AFTER
        )
        return self._to_entity(doc) if doc else None

    async def reclaim_stale_jobs(self, stale_timeout_seconds: int = 300) -> list[EvaluationJob]:
        """Scan and recover or fail stale in-flight jobs stranded by crashed workers."""
        now = datetime.now(UTC)
        stale_threshold = now - timedelta(seconds=stale_timeout_seconds)
        query = {
            "status": EvaluationJobStatus.PROCESSING.value,
            "$or": [
                {"lease_expires_at": {"$lt": now}},
                {"locked_at": {"$lt": stale_threshold}},
            ],
        }
        cursor = self.collection.find(query)
        stale_jobs: list[EvaluationJob] = []

        async for doc in cursor:
            job = self._to_entity(doc)
            stale_jobs.append(job)
            if job.attempt_count >= job.max_attempts:
                await self.collection.update_one(
                    {"_id": job.id},
                    {
                        "$set": {
                            "status": EvaluationJobStatus.FAILED.value,
                            "error_message": (
                                f"Evaluation timed out and exceeded max attempts ({job.max_attempts})."
                            ),
                            "lease_token": None,
                            "lease_expires_at": None,
                            "updated_at": now,
                        }
                    },
                )
            else:
                await self.collection.update_one(
                    {"_id": job.id},
                    {
                        "$set": {
                            "status": EvaluationJobStatus.PENDING.value,
                            "locked_at": None,
                            "worker_id": None,
                            "lease_token": None,
                            "lease_expires_at": None,
                            "updated_at": now,
                        }
                    },
                )

        return stale_jobs

    async def list_completed_without_results(
        self, older_than_seconds: int = 10, limit: int = 50
    ) -> list[EvaluationJob]:
        """
        Identify COMPLETED evaluation jobs whose evaluation_result_id does not
        resolve to an existing result document in writing_evaluation_results.
        """
        now = datetime.now(UTC)
        threshold = (
            now - timedelta(seconds=older_than_seconds)
            if older_than_seconds > 0
            else now + timedelta(seconds=1)
        )
        pipeline = [
            {
                "$match": {
                    "status": EvaluationJobStatus.COMPLETED.value,
                    "updated_at": {"$lte": threshold},
                }
            },
            {
                "$lookup": {
                    "from": "writing_evaluation_results",
                    "let": {"eval_id": "$evaluation_result_id", "sub_id": "$submission_id"},
                    "pipeline": [
                        {
                            "$match": {
                                "$expr": {
                                    "$and": [
                                        {"$eq": ["$_id", "$$eval_id"]},
                                        {"$eq": ["$submission_id", "$$sub_id"]},
                                    ]
                                }
                            }
                        }
                    ],
                    "as": "results",
                }
            },
            {"$match": {"results": {"$size": 0}}},
            {"$sort": {"updated_at": DESCENDING}},
            {"$limit": limit},
        ]
        cursor = await self.collection.aggregate(pipeline)
        return [self._to_entity(doc) async for doc in cursor]

    async def reset_completed_job_to_recoverable(
        self,
        job_id: str,
        new_status: EvaluationJobStatus,
        error_message: str | None = None,
    ) -> bool:
        """
        Transition a broken COMPLETED job into an explicitly recoverable state (PENDING or FAILED)
        using a safe, atomic fenced update on status == 'completed'.
        """
        now = datetime.now(UTC)
        update_fields: dict[str, Any] = {
            "status": new_status.value,
            "updated_at": now,
        }
        if new_status == EvaluationJobStatus.PENDING:
            update_fields.update(
                {
                    "evaluation_result_id": None,
                    "locked_at": None,
                    "worker_id": None,
                    "lease_token": None,
                    "lease_expires_at": None,
                    "error_message": error_message
                    or "Evaluation result projection missing; reset to pending for retry.",
                }
            )
        elif new_status == EvaluationJobStatus.FAILED:
            update_fields.update(
                {
                    "evaluation_result_id": None,
                    "lease_token": None,
                    "lease_expires_at": None,
                    "error_message": error_message
                    or "Evaluation result projection missing and unrecoverable.",
                }
            )

        res = await self.collection.update_one(
            {"_id": job_id, "status": EvaluationJobStatus.COMPLETED.value},
            {"$set": update_fields},
        )
        return res.matched_count > 0


class PyMongoWritingEvaluationResultRepository(IWritingEvaluationResultRepository):
    """MongoDB repository for persisted authoritative writing evaluation results."""

    def __init__(self, db: AsyncDatabase):
        self.collection = db["writing_evaluation_results"]

    async def ensure_indexes(self) -> None:
        await self.collection.create_index(
            [("submission_id", ASCENDING)],
            unique=True,
            name="eval_result_submission_unique_idx",
        )
        await self.collection.create_index(
            [("job_id", ASCENDING)],
            name="eval_result_job_idx",
        )
        await self.collection.create_index(
            [("student_id", ASCENDING), ("evaluated_at", DESCENDING)],
            name="eval_result_student_idx",
        )

    def _to_entity(self, doc: dict[str, Any]) -> WritingEvaluationResult:
        return WritingEvaluationResult(
            id=str(doc["_id"]),
            submission_id=str(doc.get("submission_id", "")),
            job_id=str(doc.get("job_id", "")),
            student_id=str(doc.get("student_id", "")),
            organization_id=doc.get("organization_id"),
            task_type=WritingTaskType(doc.get("task_type", WritingTaskType.TASK_1.value)),
            model_name=str(doc.get("model_name", "")),
            model_version=str(doc.get("model_version", "1.0.0")),
            provider_name=str(doc.get("provider_name", "")),
            rubric_version=str(doc.get("rubric_version", "2026.1")),
            lease_version=int(doc.get("lease_version", 1)),
            overall_band=float(doc.get("overall_band", 0.0)),
            criteria_scores=CriteriaScores(**doc.get("criteria_scores", {})),
            criteria_feedback=CriteriaFeedback(**doc.get("criteria_feedback", {})),
            summary=str(doc.get("summary", "")),
            strengths=doc.get("strengths", []),
            weaknesses=doc.get("weaknesses", []),
            suggestions=doc.get("suggestions", []),
            diagnosis=DiagnosisDetail(**doc.get("diagnosis", {})),
            detections=[DetectionItem(**item) for item in doc.get("detections", [])],
            raw_provider_payload=doc.get("raw_provider_payload", {}),
            evaluated_at=doc.get("evaluated_at", datetime.now(UTC)),
            created_at=doc.get("created_at", datetime.now(UTC)),
            updated_at=doc.get("updated_at", datetime.now(UTC)),
        )

    async def create(self, result: WritingEvaluationResult) -> WritingEvaluationResult:
        doc = result.model_dump()
        doc["task_type"] = result.task_type.value
        existing = await self.collection.find_one({"submission_id": result.submission_id})
        if existing:
            # Stale lease guard: Do not allow an older lease version to overwrite a newer result
            existing_lease_version = int(existing.get("lease_version", 1))
            if result.lease_version < existing_lease_version:
                return self._to_entity(existing)

            # Preserve original created_at if already exists
            if "created_at" in existing:
                doc["created_at"] = existing["created_at"]

            # Exact result identity: enforce authoritative result.id as _id
            if str(existing["_id"]) == result.id:
                doc["_id"] = result.id
                await self.collection.replace_one({"_id": result.id}, doc)
            else:
                # Destructive replacement safety guard:
                # Never delete/replace an existing result if it belongs to a different job, student, or tenant
                existing_job_id = existing.get("job_id")
                if existing_job_id and existing_job_id != result.job_id:
                    raise WritingDomainException(
                        f"Cannot overwrite evaluation result '{existing['_id']}' belonging to another job '{existing_job_id}'."
                    )
                existing_student_id = existing.get("student_id")
                if existing_student_id and existing_student_id != result.student_id:
                    raise WritingDomainException(
                        f"Cannot overwrite evaluation result belonging to another student '{existing_student_id}'."
                    )
                existing_org_id = existing.get("organization_id")
                if (
                    existing_org_id
                    and result.organization_id
                    and existing_org_id != result.organization_id
                ):
                    raise WritingDomainException(
                        f"Cannot overwrite evaluation result belonging to another organization '{existing_org_id}'."
                    )

                # Safely delete the obsolete projection belonging strictly to this job and submission
                delete_filter: dict[str, Any] = {
                    "_id": existing["_id"],
                    "submission_id": result.submission_id,
                }
                if result.job_id:
                    delete_filter["job_id"] = result.job_id
                await self.collection.delete_one(delete_filter)
                doc["_id"] = result.id
                await self.collection.insert_one(doc)
        else:
            doc["_id"] = result.id
            try:
                await self.collection.insert_one(doc)
            except Exception as exc:
                if "duplicate key" in str(exc).lower() or "e11000" in str(exc).lower():
                    existing = await self.collection.find_one(
                        {"submission_id": result.submission_id}
                    )
                    if existing:
                        if str(existing["_id"]) == result.id:
                            return self._to_entity(existing)
                        existing_lease_version = int(existing.get("lease_version", 1))
                        if result.lease_version >= existing_lease_version:
                            existing_job_id = existing.get("job_id")
                            if existing_job_id and existing_job_id != result.job_id:
                                raise WritingDomainException(
                                    f"Cannot overwrite evaluation result '{existing['_id']}' belonging to another job '{existing_job_id}'."
                                ) from exc
                            delete_filter = {
                                "_id": existing["_id"],
                                "submission_id": result.submission_id,
                            }
                            if result.job_id:
                                delete_filter["job_id"] = result.job_id
                            await self.collection.delete_one(delete_filter)
                            doc["_id"] = result.id
                            if "created_at" in existing:
                                doc["created_at"] = existing["created_at"]
                            await self.collection.insert_one(doc)
                            return result
                        return self._to_entity(existing)
                raise
        return result

    async def get_by_id(self, result_id: str) -> WritingEvaluationResult | None:
        doc = await self.collection.find_one({"_id": result_id})
        return self._to_entity(doc) if doc else None

    async def get_by_submission_id(self, submission_id: str) -> WritingEvaluationResult | None:
        doc = await self.collection.find_one({"submission_id": submission_id})
        return self._to_entity(doc) if doc else None

    async def get_by_job_id(self, job_id: str) -> WritingEvaluationResult | None:
        doc = await self.collection.find_one({"job_id": job_id})
        return self._to_entity(doc) if doc else None


class PyMongoTeacherReviewRepository(ITeacherReviewRepository):
    """MongoDB repository for human teacher reviews and overrides."""

    def __init__(self, db: AsyncDatabase):
        self.collection = db["writing_teacher_reviews"]

    async def ensure_indexes(self) -> None:
        await self.collection.create_index(
            [("submission_id", ASCENDING)],
            name="teacher_review_submission_idx",
        )
        await self.collection.create_index(
            [("teacher_id", ASCENDING), ("reviewed_at", DESCENDING)],
            name="teacher_review_teacher_idx",
        )

    def _to_entity(self, doc: dict[str, Any]) -> TeacherReview:
        return TeacherReview(
            id=str(doc["_id"]),
            submission_id=str(doc.get("submission_id", "")),
            evaluation_result_id=str(doc.get("evaluation_result_id", "")),
            teacher_id=str(doc.get("teacher_id", "")),
            teacher_email=str(doc.get("teacher_email", "")),
            organization_id=doc.get("organization_id"),
            overall_band_override=doc.get("overall_band_override"),
            criteria_overrides=doc.get("criteria_overrides", {}),
            feedback=str(doc.get("feedback", "")),
            reviewed_at=doc.get("reviewed_at", datetime.now(UTC)),
            created_at=doc.get("created_at", datetime.now(UTC)),
            updated_at=doc.get("updated_at", datetime.now(UTC)),
        )

    async def create(self, review: TeacherReview) -> TeacherReview:
        doc = review.model_dump()
        doc["_id"] = review.id
        await self.collection.insert_one(doc)
        return review

    async def get_by_submission_id(self, submission_id: str) -> TeacherReview | None:
        doc = await self.collection.find_one({"submission_id": submission_id})
        return self._to_entity(doc) if doc else None
