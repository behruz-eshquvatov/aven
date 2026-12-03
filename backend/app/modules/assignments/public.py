import asyncio
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from pymongo.asynchronous.database import AsyncDatabase

from app.modules.assignments.application.additional_progression import (
    PRACTICE_LOCKED_MESSAGE as PRACTICE_LOCKED_MESSAGE,
)
from app.modules.assignments.application.additional_progression import (
    get_additional_statuses,
    has_passing_practice_band,
)
from app.modules.assignments.application.additional_progression import (
    practice_statuses as practice_statuses,
)
from app.modules.assignments.application.additional_progression import (
    resolve_practice_key as resolve_practice_key,
)
from app.modules.assignments.application.daily_curriculum import (
    DailyCurriculumResponse as DailyCurriculumResponse,
)
from app.modules.assignments.application.daily_curriculum import (
    ExaminationTitles,
    GetDailyCurriculum,
    WritingTopics,
)
from app.modules.assignments.application.dtos import (
    AdditionalTaskCompletionDTO as AdditionalTaskCompletionDTO,
)
from app.modules.assignments.application.dtos import AssignmentDTO
from app.modules.assignments.application.dtos import (
    LegacyClassroomTaskAttemptDTO as LegacyClassroomTaskAttemptDTO,
)
from app.modules.assignments.application.dtos import (
    RecentCompletedTasksDTO as RecentCompletedTasksDTO,
)
from app.modules.assignments.application.dtos import ResultHistoryDTO as ResultHistoryDTO
from app.modules.assignments.application.dtos import (
    ResultsCenterAttemptDetailDTO as ResultsCenterAttemptDetailDTO,
)
from app.modules.assignments.application.dtos import ResultsCenterDTO as ResultsCenterDTO
from app.modules.assignments.application.dtos import (
    ResultsCenterGroupAttemptsDTO as ResultsCenterGroupAttemptsDTO,
)
from app.modules.assignments.application.dtos import TaskResultDetailDTO as TaskResultDetailDTO
from app.modules.assignments.application.dtos import (
    WritingResultRedirectDTO as WritingResultRedirectDTO,
)
from app.modules.assignments.application.result_history import (
    ExamResultCatalog,
    StudentTaskResults,
    WritingResultCatalog,
)
from app.modules.assignments.application.result_history import (
    InvalidTaskResultQuery as InvalidTaskResultQuery,
)
from app.modules.assignments.application.result_history import (
    TaskResultNotFound as TaskResultNotFound,
)
from app.modules.assignments.application.results_center import (
    ExamResultMetadata,
    ResultsCenter,
    WritingAnalysisLookup,
    WritingResultMetadata,
)
from app.modules.assignments.application.task_attempts import (
    ListRecentCompletedTasksUseCase,
    latest_additional_completions,
)
from app.modules.assignments.application.task_attempts import (
    recent_completed_category as recent_completed_category,
)
from app.modules.assignments.application.task_attempts import (
    recent_completed_limit as recent_completed_limit,
)
from app.modules.assignments.application.teacher_attempt_history import (
    TeacherLegacyAttemptFallback as TeacherLegacyAttemptFallback,
)
from app.modules.assignments.application.teacher_attempt_history import (
    TeacherLegacyAttemptRow as TeacherLegacyAttemptRow,
)
from app.modules.assignments.application.teacher_attempt_history import TeacherTaskAttemptHistory
from app.modules.assignments.application.use_cases import ListClassAssignmentsUseCase
from app.modules.assignments.domain.entities import DailyTaskUnit as DailyTaskUnit
from app.modules.assignments.infrastructure.repositories import (
    PyMongoAssignmentRepository,
    PyMongoDailyTaskUnitRepository,
    PyMongoStudentTaskAttemptRepository,
    PyMongoStudentUnitProgressRepository,
)
from app.modules.classrooms.public import ClassroomService


@dataclass(frozen=True)
class StudentDirectoryPerformance:
    attempts: dict[str, dict[str, Any]]
    units: dict[str, dict[str, Any]]
    weakness_attempts: list[dict[str, Any]]


class StudentPerformanceService:
    def __init__(self, db: AsyncDatabase):
        self.attempts = PyMongoStudentTaskAttemptRepository(db)
        self.units = PyMongoStudentUnitProgressRepository(db)
        self.curriculum = PyMongoDailyTaskUnitRepository(db)

    async def get_student_analytics_inputs(
        self, student_id: str, start: datetime | None, end: datetime
    ) -> tuple[list[dict[str, Any]], list[DailyTaskUnit]]:
        attempts, units = await asyncio.gather(
            self.attempts.list_analytics_attempts(student_id, start, end),
            self.curriculum.list_published_curriculum(),
        )
        return attempts, units

    async def get_student_directory_performance(
        self, student_ids: list[str]
    ) -> StudentDirectoryPerformance:
        attempts, units, weakness_attempts = await asyncio.gather(
            self.attempts.summarize_directory_attempts(student_ids),
            self.units.summarize_directory_units(student_ids),
            self.attempts.list_directory_weakness_inputs(student_ids),
        )
        return StudentDirectoryPerformance(
            attempts={row["_id"]: row for row in attempts},
            units={row["_id"]: row for row in units},
            weakness_attempts=weakness_attempts,
        )


class IAssignmentService(ABC):
    @abstractmethod
    async def list_published_assignments(self, classroom_id: str) -> list[AssignmentDTO]: ...

    @abstractmethod
    async def get_assignment(self, assignment_id: str) -> AssignmentDTO | None: ...


class AssignmentService(IAssignmentService):
    def __init__(self, db: AsyncDatabase):
        self.assignment_repo = PyMongoAssignmentRepository(db)
        self.classroom_service = ClassroomService(db)

    @staticmethod
    async def list_daily_curriculum(
        db: AsyncDatabase,
        *,
        student_id: str,
        email: str,
        created_at: datetime | None,
        status_filter: str | None,
        examinations: ExaminationTitles,
        writing: WritingTopics,
    ) -> DailyCurriculumResponse:
        use_case = GetDailyCurriculum(
            PyMongoDailyTaskUnitRepository(db),
            PyMongoStudentTaskAttemptRepository(db),
            examinations,
            writing,
        )
        return await use_case.execute(student_id, email, created_at, status_filter)

    @staticmethod
    async def list_classroom_task_attempts(
        db: AsyncDatabase, student_id: str
    ) -> list[LegacyClassroomTaskAttemptDTO]:
        return await PyMongoStudentTaskAttemptRepository(db).list_classroom_task_attempts(
            student_id
        )

    @staticmethod
    def teacher_task_attempt_history(
        db: AsyncDatabase,
        examinations: ExamResultMetadata,
        writing: WritingResultMetadata,
        writing_analysis: WritingAnalysisLookup,
    ) -> TeacherTaskAttemptHistory:
        attempts = PyMongoStudentTaskAttemptRepository(db)
        return TeacherTaskAttemptHistory(
            attempts, ResultsCenter(attempts, examinations, writing), writing_analysis
        )

    @staticmethod
    async def get_practice_statuses(
        db: AsyncDatabase,
        student_id: str,
        task_type: str,
        source: str,
        refs: list[str],
        practice_key: str = "",
    ) -> dict[str, str]:
        return await get_additional_statuses(
            PyMongoStudentTaskAttemptRepository(db),
            student_id,
            task_type,
            source,
            refs,
            practice_key,
        )

    @staticmethod
    async def record_practice_exam_attempt(
        db: AsyncDatabase, exam_attempt_id: str, attempt: dict[str, Any]
    ) -> dict[str, Any]:
        return await PyMongoStudentTaskAttemptRepository(db).save_general_attempt(
            {**attempt, "attemptCategory": "additional", "status": "completed"},
            f"graded-exam:{exam_attempt_id}",
            exam_attempt_id,
        )

    @staticmethod
    async def get_listening_part_completions(
        db: AsyncDatabase, student_id: str, task_refs: list[str]
    ) -> tuple[dict[str, AdditionalTaskCompletionDTO], dict[str, AdditionalTaskCompletionDTO]]:
        records = await PyMongoStudentTaskAttemptRepository(db).list_additional_completions(
            student_id, "listening", task_refs
        )
        return (
            latest_additional_completions(records, "listening_part"),
            latest_additional_completions(
                [record for record in records if has_passing_practice_band(record)],
                "listening_part",
            ),
        )

    @staticmethod
    async def update_student_daily_tasks(
        db: AsyncDatabase, student_email: str, units: list[dict[str, Any]]
    ) -> list[dict[str, Any]] | None:
        normalized = student_email.strip().lower()
        for col_name in ("studentdailytasks", "student_daily_tasks"):
            doc = await db[col_name].find_one_and_update(
                {"studentId": normalized},
                {"$set": {"units": units}},
                return_document=True,
            )
            if doc:
                return doc.get("units", [])
        return None

    @staticmethod
    async def update_task_status(
        db: AsyncDatabase,
        student_email: str,
        unit_id: str,
        task_id: str,
        status: str,
    ) -> tuple[dict[str, Any] | None, str | None]:
        normalized = student_email.strip().lower()
        col_name = None
        doc = None
        for candidate in ("studentdailytasks", "student_daily_tasks"):
            doc = await db[candidate].find_one({"studentId": normalized})
            if doc:
                col_name = candidate
                break
        if not doc or not col_name:
            return None, f"Daily tasks not found for student '{normalized}'"

        units = doc.get("units") or []
        unit = next((u for u in units if u.get("unitId") == unit_id), None)
        if not unit:
            return None, f"Unit '{unit_id}' not found"
        task = next((t for t in (unit.get("tasks") or []) if t.get("taskId") == task_id), None)
        if not task:
            return None, f"Task '{task_id}' not found"

        task["status"] = status
        await db[col_name].update_one({"_id": doc["_id"]}, {"$set": {"units": units}})
        return task, None

    @staticmethod
    async def list_student_recent_completions(
        db: AsyncDatabase,
        student_id: str,
        limit: str | None,
        attempt_category: str | None,
    ) -> RecentCompletedTasksDTO:
        use_case = ListRecentCompletedTasksUseCase(PyMongoStudentTaskAttemptRepository(db))
        return await use_case.execute(student_id, limit=limit, attempt_category=attempt_category)

    @staticmethod
    async def get_student_writing_redirect(
        db: AsyncDatabase,
        student_id: str,
        task_group_id: str,
        attempt_ref: str,
        examinations: ExamResultMetadata,
        writing: WritingResultMetadata,
    ) -> WritingResultRedirectDTO:
        use_case = ResultsCenter(PyMongoStudentTaskAttemptRepository(db), examinations, writing)
        return await use_case.get_writing_redirect(student_id, task_group_id, attempt_ref)

    @staticmethod
    async def list_student_result_groups(
        db: AsyncDatabase,
        student_id: str,
        category: str | None,
        examinations: ExamResultMetadata,
        writing: WritingResultMetadata,
    ) -> ResultsCenterDTO:
        use_case = ResultsCenter(PyMongoStudentTaskAttemptRepository(db), examinations, writing)
        return await use_case.list_groups(student_id, category)

    @staticmethod
    async def list_student_result_group_attempts(
        db: AsyncDatabase,
        student_id: str,
        task_group_id: str,
        sort: str | None,
        examinations: ExamResultMetadata,
        writing: WritingResultMetadata,
    ) -> ResultsCenterGroupAttemptsDTO:
        use_case = ResultsCenter(PyMongoStudentTaskAttemptRepository(db), examinations, writing)
        return await use_case.list_group_attempts(student_id, task_group_id, sort)

    @staticmethod
    async def get_student_result_group_attempt(
        db: AsyncDatabase,
        student_id: str,
        student_email: str,
        task_group_id: str,
        attempt_ref: str,
        examinations: ExamResultMetadata,
        writing: WritingResultMetadata,
        writing_analysis: WritingAnalysisLookup,
    ) -> ResultsCenterAttemptDetailDTO:
        use_case = ResultsCenter(PyMongoStudentTaskAttemptRepository(db), examinations, writing)
        return await use_case.get_group_attempt_detail(
            student_id, student_email, task_group_id, attempt_ref, writing_analysis
        )

    @staticmethod
    async def get_student_result_history(
        db: AsyncDatabase,
        student_id: str,
        category: str | None,
        examinations: ExamResultCatalog,
        writing: WritingResultCatalog,
    ) -> ResultHistoryDTO:
        use_case = StudentTaskResults(
            PyMongoStudentTaskAttemptRepository(db), examinations, writing
        )
        return await use_case.get_history(student_id, category)

    @staticmethod
    async def get_student_task_result(
        db: AsyncDatabase,
        student_id: str,
        examinations: ExamResultCatalog,
        writing: WritingResultCatalog,
        *,
        task_type: str | None,
        task_ref_id: str | None,
        source_type: str | None,
        attempt_number: str | None,
    ) -> TaskResultDetailDTO:
        use_case = StudentTaskResults(
            PyMongoStudentTaskAttemptRepository(db), examinations, writing
        )
        return await use_case.get_task_detail(
            student_id, task_type, task_ref_id, source_type, attempt_number
        )

    async def list_published_assignments(self, classroom_id: str) -> list[AssignmentDTO]:
        use_case = ListClassAssignmentsUseCase(self.assignment_repo, self.classroom_service)
        return await use_case.execute(classroom_id=classroom_id)

    async def get_assignment(self, assignment_id: str) -> AssignmentDTO | None:
        entity = await self.assignment_repo.get_by_id(assignment_id)
        if not entity:
            return None
        return AssignmentDTO(
            id=entity.id,
            classroom_id=entity.classroom_id,
            teacher_id=entity.teacher_id,
            organization_id=entity.organization_id,
            title=entity.title,
            instructions=entity.instructions,
            assignment_type=entity.assignment_type,
            content_ref_id=entity.content_ref_id,
            due_at=entity.due_at,
            status=entity.status,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
        )
