from datetime import UTC, datetime
from typing import Any

from pymongo.asynchronous.database import AsyncDatabase

from app.modules.examinations.application.interfaces import (
    IExaminationAttemptRepository,
)
from app.modules.examinations.domain.entities import (
    AttemptStatus,
    ExaminationAttempt,
    ExaminationEvaluation,
    QuestionResultItem,
    QuestionSnapshotItem,
    SectionType,
)


def _ensure_utc(dt: Any) -> datetime | None:
    if dt is None:
        return None
    if isinstance(dt, datetime):
        if dt.tzinfo is None:
            return dt.replace(tzinfo=UTC)
        return dt
    return None


def _doc_to_attempt(doc: dict[str, Any]) -> ExaminationAttempt:
    snapshot_items = [
        QuestionSnapshotItem(
            question_id=item["questionId"],
            question_number=item["questionNumber"],
            block_id=item["blockId"],
            part_number=item.get("partNumber"),
            block_type=item.get("blockType", ""),
            question_family=item.get("questionFamily", ""),
            instruction=item.get("instruction"),
            max_words=item.get("maxWords"),
            display_title=item.get("displayTitle"),
            options=item.get("options", []),
            accepted_answers=item.get("acceptedAnswers", []),
        )
        for item in doc.get("questionSnapshot", [])
    ]

    eval_data = doc.get("evaluation")
    evaluation = None
    if eval_data:
        res_items = [
            QuestionResultItem(
                question_id=r["questionId"],
                question_number=r["questionNumber"],
                student_answer=r.get("studentAnswer", ""),
                accepted_answers=r.get("acceptedAnswers", []),
                is_correct=r.get("isCorrect", False),
            )
            for r in eval_data.get("results", [])
        ]
        evaluation = ExaminationEvaluation(
            raw_score=eval_data.get("rawScore", 0),
            total_questions=eval_data.get("totalQuestions", 0),
            percentage=eval_data.get("percentage", 0.0),
            band_score=eval_data.get("bandScore", 0.0),
            incorrect_count=eval_data.get("incorrectCount", 0),
            incorrect_question_numbers=eval_data.get("incorrectQuestionNumbers", []),
            results=res_items,
        )

    raw_status = doc.get("status", "in_progress")
    status_val = AttemptStatus.SUBMITTED if raw_status == "completed" else AttemptStatus(raw_status)

    return ExaminationAttempt(
        id=str(doc["_id"]),
        student_id=str(doc["studentId"]),
        organization_id=doc.get("organizationId"),
        assignment_id=doc.get("assignmentId"),
        test_id=str(doc["testId"]),
        test_title=doc.get("testTitle", ""),
        section=SectionType(doc.get("section", "listening")),
        status=status_val,
        attempt_number=doc.get("attemptNumber", 1),
        duration_seconds=doc.get("durationSeconds", 1800),
        grace_period_seconds=doc.get("gracePeriodSeconds", 15),
        started_at=_ensure_utc(doc.get("startedAt")) or datetime.now(UTC),
        expires_at=_ensure_utc(doc.get("expiresAt")) or datetime.now(UTC),
        submitted_at=_ensure_utc(doc.get("submittedAt")),
        submit_reason=doc.get("submitReason"),
        question_snapshot=snapshot_items,
        saved_answers=doc.get("savedAnswers", {}),
        evaluation=evaluation,
        created_at=_ensure_utc(doc.get("createdAt", doc["startedAt"])) or datetime.now(UTC),
        updated_at=_ensure_utc(doc.get("updatedAt", doc["startedAt"])) or datetime.now(UTC),
    )


def _attempt_to_doc(attempt: ExaminationAttempt) -> dict[str, Any]:
    snapshot_docs = [
        {
            "questionId": q.question_id,
            "questionNumber": q.question_number,
            "blockId": q.block_id,
            "partNumber": q.part_number,
            "blockType": q.block_type,
            "questionFamily": q.question_family,
            "instruction": q.instruction,
            "maxWords": q.max_words,
            "displayTitle": q.display_title,
            "options": q.options,
            "acceptedAnswers": q.accepted_answers,
        }
        for q in attempt.question_snapshot
    ]

    eval_doc = None
    if attempt.evaluation:
        eval_doc = {
            "rawScore": attempt.evaluation.raw_score,
            "totalQuestions": attempt.evaluation.total_questions,
            "percentage": attempt.evaluation.percentage,
            "bandScore": attempt.evaluation.band_score,
            "incorrectCount": attempt.evaluation.incorrect_count,
            "incorrectQuestionNumbers": attempt.evaluation.incorrect_question_numbers,
            "results": [
                {
                    "questionId": r.question_id,
                    "questionNumber": r.question_number,
                    "studentAnswer": r.student_answer,
                    "acceptedAnswers": r.accepted_answers,
                    "isCorrect": r.is_correct,
                }
                for r in attempt.evaluation.results
            ],
        }

    return {
        "_id": attempt.id,
        "studentId": attempt.student_id,
        "organizationId": attempt.organization_id,
        "assignmentId": attempt.assignment_id,
        "testId": attempt.test_id,
        "testTitle": attempt.test_title,
        "section": attempt.section.value,
        "status": attempt.status.value,
        "attemptNumber": attempt.attempt_number,
        "durationSeconds": attempt.duration_seconds,
        "gracePeriodSeconds": attempt.grace_period_seconds,
        "startedAt": attempt.started_at,
        "expiresAt": attempt.expires_at,
        "submittedAt": attempt.submitted_at,
        "submitReason": attempt.submit_reason,
        "savedAnswers": attempt.saved_answers,
        "questionSnapshot": snapshot_docs,
        "evaluation": eval_doc,
        "createdAt": attempt.created_at,
        "updatedAt": attempt.updated_at,
    }


class PyMongoExaminationAttemptRepository(IExaminationAttemptRepository):
    def __init__(self, db: AsyncDatabase):
        self.collection = db["examination_attempts"]

    async def get_by_id(self, attempt_id: str) -> ExaminationAttempt | None:
        doc = await self.collection.find_one({"_id": attempt_id})
        return _doc_to_attempt(doc) if doc else None

    async def get_by_id_for_student(
        self, attempt_id: str, student_id: str
    ) -> ExaminationAttempt | None:
        doc = await self.collection.find_one({"_id": attempt_id, "studentId": student_id})
        return _doc_to_attempt(doc) if doc else None

    async def get_active_attempt(self, student_id: str, test_id: str) -> ExaminationAttempt | None:
        doc = await self.collection.find_one(
            {
                "studentId": student_id,
                "testId": test_id,
                "status": AttemptStatus.IN_PROGRESS.value,
            }
        )
        return _doc_to_attempt(doc) if doc else None

    async def get_latest_block_attempt(
        self, student_id: str, block_id: str
    ) -> dict[str, Any] | None:
        legacy_doc = await self.collection.database["listening_attempts"].find_one(
            {"studentId": student_id, "blockId": block_id},
            sort=[("submittedAt", -1), ("createdAt", -1)],
        )
        if legacy_doc:
            return {
                "id": str(legacy_doc.get("_id")),
                "studentId": legacy_doc.get("studentId"),
                "blockId": legacy_doc.get("blockId"),
                "testId": legacy_doc.get("testId"),
                "totalQuestions": legacy_doc.get("totalQuestions", 0),
                "correctCount": legacy_doc.get("correctCount", 0),
                "score": legacy_doc.get("score"),
                "bandScore": legacy_doc.get("bandScore"),
                "submittedAt": legacy_doc.get("submittedAt"),
                "createdAt": legacy_doc.get("createdAt"),
            }

        native_doc = await self.collection.find_one(
            {"studentId": student_id, "testId": block_id},
            sort=[("submittedAt", -1), ("createdAt", -1)],
        )
        if not native_doc:
            return None
        ev = native_doc.get("evaluation") or {}
        return {
            "id": str(native_doc.get("_id")),
            "studentId": native_doc.get("studentId"),
            "blockId": block_id,
            "testId": native_doc.get("testId"),
            "status": native_doc.get("status"),
            "totalQuestions": ev.get("totalQuestions", 0),
            "correctCount": ev.get("rawScore", 0),
            "bandScore": ev.get("bandScore"),
            "submittedAt": native_doc.get("submittedAt"),
            "createdAt": native_doc.get("createdAt"),
        }

    async def list_by_student(
        self,
        student_id: str,
        limit: int = 50,
        status: AttemptStatus | str | list[AttemptStatus | str] | None = None,
    ) -> list[ExaminationAttempt]:
        query: dict[str, Any] = {"studentId": student_id}
        if status is not None:
            if isinstance(status, (list, tuple, set)):
                status_vals = [s.value if hasattr(s, "value") else str(s) for s in status]
                query["status"] = {"$in": status_vals}
            else:
                status_val = status.value if hasattr(status, "value") else str(status)
                query["status"] = status_val

        sort_fields = (
            [("submittedAt", -1), ("createdAt", -1)] if status is not None else [("createdAt", -1)]
        )
        cursor = self.collection.find(query).sort(sort_fields).limit(limit)
        attempts = []
        async for doc in cursor:
            attempts.append(_doc_to_attempt(doc))
        return attempts

    async def count_attempts(self, student_id: str, test_id: str) -> int:
        return await self.collection.count_documents({"studentId": student_id, "testId": test_id})

    async def list_by_assignment(
        self, assignment_id: str, limit: int = 200
    ) -> list[ExaminationAttempt]:
        cursor = (
            self.collection.find({"assignmentId": assignment_id})
            .sort("submittedAt", -1)
            .limit(limit)
        )
        attempts = []
        async for doc in cursor:
            attempts.append(_doc_to_attempt(doc))
        return attempts

    async def count_assignment_attempts(self, student_id: str, assignment_id: str) -> int:
        return await self.collection.count_documents(
            {"studentId": student_id, "assignmentId": assignment_id}
        )

    async def save(self, attempt: ExaminationAttempt) -> None:
        doc = _attempt_to_doc(attempt)
        await self.collection.replace_one({"_id": attempt.id}, doc, upsert=True)

    async def update_answers(self, attempt_id: str, answers: dict[str, Any]) -> None:
        now = datetime.now(UTC)
        await self.collection.update_one(
            {"_id": attempt_id},
            {"$set": {"savedAnswers": answers, "updatedAt": now}},
        )
