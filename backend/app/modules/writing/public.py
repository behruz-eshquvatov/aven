import asyncio
from abc import ABC, abstractmethod
from collections import defaultdict
from datetime import UTC, datetime
from math import isfinite
from typing import Any, Literal

from pymongo.asynchronous.database import AsyncDatabase

from app.modules.writing.application.dtos import (
    LegacyWritingAnalysisDTO as LegacyWritingAnalysisDTO,
)
from app.modules.writing.application.dtos import (
    WritingEvaluationResultDTO,
    WritingSubmissionDTO,
)
from app.modules.writing.domain.entities import (
    WritingEvaluationResult,
    WritingSubmission,
    WritingTaskType,
)
from app.modules.writing.infrastructure.catalog_repository import PyMongoWritingCatalogRepository
from app.modules.writing.infrastructure.repositories import (
    PyMongoLegacyWritingAnalysisRepository,
    PyMongoWritingEvaluationResultRepository,
    PyMongoWritingSubmissionRepository,
)


class IWritingService(ABC):
    """Public contract exposed by Writing module to other modules."""

    @abstractmethod
    async def get_submission(self, submission_id: str) -> WritingSubmissionDTO | None: ...

    @abstractmethod
    async def get_evaluation_result(
        self, submission_id: str
    ) -> WritingEvaluationResultDTO | None: ...

    @abstractmethod
    async def list_student_submissions(
        self, student_id: str, limit: int = 50, skip: int = 0
    ) -> list[WritingSubmissionDTO]: ...


class WritingCatalogService:
    def __init__(self, db: AsyncDatabase):
        self.repository = PyMongoWritingCatalogRepository(db)

    async def get_result_topics(self, ids: set[str], *, task_number: int) -> dict[str, str]:
        return await self.repository.get_result_topics(ids, task_number=task_number)

    async def list_additional_task_refs(self, task_number: int, task_ref: str) -> list[str]:
        return await self.repository.list_additional_task_refs(task_number, task_ref)

    async def get_result_metadata(
        self, ids: set[str], *, task_number: int
    ) -> dict[str, dict[str, str]]:
        return await self.repository.get_result_metadata(ids, task_number=task_number)

    async def list_curriculum_prompt_sources(
        self, task_number: Literal[1, 2]
    ) -> list[dict[str, Any]]:
        return await self.repository.list_curriculum_prompt_sources(task_number)


class LegacyWritingAnalysisService:
    def __init__(self, db: AsyncDatabase):
        self.repository = PyMongoLegacyWritingAnalysisRepository(db)
        self.results = PyMongoWritingEvaluationResultRepository(db)
        self.submissions = PyMongoWritingSubmissionRepository(db)

    async def list_directory_weakness_inputs(
        self, student_ids: list[str]
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        task1, task2 = await asyncio.gather(
            self.repository.list_directory_weakness_inputs(WritingTaskType.TASK_1, student_ids),
            self.repository.list_directory_weakness_inputs(WritingTaskType.TASK_2, student_ids),
        )
        return task1, task2

    async def get_verified_task_band(
        self, task_type: str, task_ref: str, analysis_id: str, student_id: str, email: str
    ) -> float | None:
        result = await self.repository.get_for_student(
            WritingTaskType(task_type), analysis_id, student_id, email, task_ref=task_ref
        )
        if result:
            band = result.get("overallBand")
            return float(band) if isinstance(band, (float, int)) and 0 <= band <= 9 else None
        native = await self.results.get_by_id(analysis_id)
        if not native or native.student_id != student_id:
            return None
        submission = await self.submissions.get_by_id(native.submission_id)
        if (
            not submission
            or submission.student_id != student_id
            or submission.task_ref_id != task_ref
        ):
            return None
        valid_types = (
            {task_type, "writing_task1_gt"} if task_type == "writing_task1" else {task_type}
        )
        return native.overall_band if submission.task_type in valid_types else None

    async def find_flagged_classroom_analyses(
        self, references: set[tuple[str, str, str]], students: dict[str, str]
    ) -> set[tuple[str, str, str]]:
        owners_by_task: dict[WritingTaskType, dict[str, set[str]]] = defaultdict(
            lambda: defaultdict(set)
        )
        for task_type, analysis_id, student_id in references:
            owners_by_task[WritingTaskType(task_type)][analysis_id].add(student_id)

        flagged = set()
        for task_type, owners_by_id in owners_by_task.items():
            reports = await self.repository.list_risk_signals(
                task_type, set(owners_by_id), students
            )
            for report in reports:
                if not _has_writing_risk_signal(report):
                    continue
                analysis_id = str(report["_id"])
                owner = str(report.get("studentUserId") or "")
                email = str(report.get("studentEmail") or "").strip().lower()
                for student_id in owners_by_id.get(analysis_id, ()):
                    if owner == student_id or (
                        not owner and email and email == students[student_id].strip().lower()
                    ):
                        flagged.add((task_type.value, analysis_id, student_id))
        return flagged

    async def get_for_student(
        self, task_type: str, analysis_id: str, student_id: str, student_email: str
    ) -> LegacyWritingAnalysisDTO | None:
        if task_type not in {"writing_task1", "writing_task2"}:
            return None
        document = await self.repository.get_for_student(
            WritingTaskType(task_type), analysis_id, student_id, student_email.strip()
        )
        if document is None:
            return None

        def number(key: str) -> float | None:
            if key not in document:
                return None
            try:
                value = float(document[key] or 0)
            except (TypeError, ValueError, OverflowError):
                return None
            return value if isfinite(value) else None

        def structured(key: str) -> Any:
            value = document.get(key)
            return value if isinstance(value, (dict, list)) else {}

        submitted_at = document.get("submittedAt")
        if isinstance(submitted_at, str):
            try:
                submitted_at = datetime.fromisoformat(submitted_at)
            except ValueError:
                submitted_at = None
        if isinstance(submitted_at, datetime):
            if submitted_at.tzinfo is None:
                submitted_at = submitted_at.replace(tzinfo=UTC)
            submitted_at = (
                submitted_at.astimezone(UTC)
                .isoformat(timespec="milliseconds")
                .replace("+00:00", "Z")
            )
        else:
            submitted_at = None

        return LegacyWritingAnalysisDTO(
            id=str(document["_id"]),
            status=str(document.get("status") or "").strip()[:40].lower(),
            overall_band=number("overallBand"),
            summary=str(document.get("summary") or "").strip()[:400],
            diagnosis=structured("diagnosis"),
            criteria_scores=structured("criteriaScores"),
            words_count=number("wordsCount"),
            time_spent_seconds=number("timeSpentSeconds"),
            submitted_at=submitted_at,
            failure_reason=str(document.get("failureReason") or "").strip()[:240],
        )


def _has_writing_risk_signal(report: dict[str, Any]) -> bool:
    def items(value: Any) -> list[Any]:
        return value if isinstance(value, list) else []

    diagnosis = report.get("diagnosis")
    values = [
        report.get("summary"),
        *items(report.get("weaknesses")),
        *items(report.get("suggestions")),
        *items(diagnosis.get("taskIssues") if isinstance(diagnosis, dict) else None),
        *(
            item.get("issue") or item.get("label")
            for item in items(report.get("detections"))
            if isinstance(item, dict)
        ),
    ]
    needles = ("off-topic", "off topic", "plagiarism", "ai-generated", "ai generated", "copied")
    return any(
        needle in value.lower() for value in values if isinstance(value, str) for needle in needles
    )


class WritingService(IWritingService):
    """Implementation of public cross-module Writing service."""

    def __init__(self, db: AsyncDatabase):
        self.sub_repo = PyMongoWritingSubmissionRepository(db)
        self.res_repo = PyMongoWritingEvaluationResultRepository(db)

    def _to_sub_dto(self, entity: WritingSubmission) -> WritingSubmissionDTO:
        return WritingSubmissionDTO(
            id=entity.id,
            student_id=entity.student_id,
            student_email=entity.student_email,
            organization_id=entity.organization_id,
            task_type=entity.task_type,
            task_ref_id=entity.task_ref_id,
            task_label=entity.task_label,
            question=entity.question,
            question_topic=entity.question_topic,
            question_meta=entity.question_meta,
            visual_asset=entity.visual_asset,
            essay_text=entity.essay_text,
            words_count=entity.words_count,
            duration_seconds=entity.duration_seconds,
            remaining_seconds_at_submit=entity.remaining_seconds_at_submit,
            time_spent_seconds=entity.time_spent_seconds,
            source=entity.source,
            attempt_category=entity.attempt_category,
            source_type=entity.source_type,
            submitted_at=entity.submitted_at,
        )

    def _to_res_dto(self, entity: WritingEvaluationResult) -> WritingEvaluationResultDTO:
        return WritingEvaluationResultDTO(
            id=entity.id,
            submission_id=entity.submission_id,
            job_id=entity.job_id,
            student_id=entity.student_id,
            organization_id=entity.organization_id,
            task_type=entity.task_type,
            model_name=entity.model_name,
            model_version=entity.model_version,
            provider_name=entity.provider_name,
            rubric_version=entity.rubric_version,
            overall_band=entity.overall_band,
            criteria_scores=entity.criteria_scores,
            criteria_feedback=entity.criteria_feedback,
            summary=entity.summary,
            strengths=entity.strengths,
            weaknesses=entity.weaknesses,
            suggestions=entity.suggestions,
            diagnosis=entity.diagnosis,
            detections=entity.detections,
            evaluated_at=entity.evaluated_at,
        )

    async def get_submission(self, submission_id: str) -> WritingSubmissionDTO | None:
        entity = await self.sub_repo.get_by_id(submission_id)
        return self._to_sub_dto(entity) if entity else None

    async def get_evaluation_result(self, submission_id: str) -> WritingEvaluationResultDTO | None:
        entity = await self.res_repo.get_by_submission_id(submission_id)
        return self._to_res_dto(entity) if entity else None

    async def list_student_submissions(
        self, student_id: str, limit: int = 50, skip: int = 0
    ) -> list[WritingSubmissionDTO]:
        entities = await self.sub_repo.list_by_student(student_id, limit=limit, skip=skip)
        return [self._to_sub_dto(e) for e in entities]
