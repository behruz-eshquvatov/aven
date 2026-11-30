import asyncio
import math
from datetime import UTC, datetime
from typing import Annotated, Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer
from pydantic.alias_generators import to_camel


def _format_utc(value: datetime) -> str:
    utc = value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)
    return utc.isoformat(timespec="milliseconds").replace("+00:00", "Z")


AdminDate = Annotated[datetime, PlainSerializer(_format_utc, return_type=str, when_used="json")]


class CatalogRecord(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    id: str = Field(serialization_alias="_id")
    status: str
    created_at: AdminDate | None
    updated_at: AdminDate | None


class AdminDailyTask(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    task_type: str
    task_ref_id: str
    order: float


class AdminDailyUnit(CatalogRecord):
    title: str
    order: float
    tasks: list[AdminDailyTask]
    tasks_count: int


class AdminDailyUnits(BaseModel):
    collection: Literal["daily_task_units"] = "daily_task_units"
    count: int
    units: list[AdminDailyUnit]


class ExamSource(CatalogRecord):
    title: str
    module: str


class WritingTask1Source(CatalogRecord):
    question_topic: str
    visual_type: str


class WritingTask2Source(CatalogRecord):
    question_topic: str
    essay_type: str


class CurriculumSourceCollections(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel)

    daily_units: str = "daily_task_units"
    reading_tests: str = "reading_tests"
    listening_tests: str = "listening_tests"
    writing_task1_items: str = "writing_task1_items"
    writing_task2_items: str = "writing_task2_items"


class CurriculumSources(BaseModel):
    reading: list[ExamSource]
    listening: list[ExamSource]
    writing_task1: list[WritingTask1Source]
    writing_task2: list[WritingTask2Source]


class AdminCurriculumSources(BaseModel):
    collections: CurriculumSourceCollections = Field(default_factory=CurriculumSourceCollections)
    sources: CurriculumSources


class AdminUnitReader(Protocol):
    async def list_admin_units(self) -> list[dict[str, Any]]: ...


class CurriculumExamCatalog(Protocol):
    async def list_curriculum_test_sources(
        self, section: Literal["reading", "listening"]
    ) -> list[dict[str, Any]]: ...


class CurriculumWritingCatalog(Protocol):
    async def list_curriculum_prompt_sources(
        self, task_number: Literal[1, 2]
    ) -> list[dict[str, Any]]: ...


def _text(value: Any) -> str:
    return " ".join(str(value or "").split())


def _order(value: Any) -> float:
    try:
        result = float(value or 0)
    except (TypeError, ValueError, OverflowError):
        return 0
    return result if math.isfinite(result) else 0


def _catalog_fields(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(row["_id"]),
        "status": _text(row.get("status")) or "draft",
        "created_at": row.get("createdAt") or None,
        "updated_at": row.get("updatedAt") or None,
    }


def _exam_source(row: dict[str, Any]) -> ExamSource:
    return ExamSource(
        **_catalog_fields(row),
        title=_text(row.get("title")) or str(row["_id"]),
        module=_text(row.get("module")),
    )


async def list_admin_daily_units(repository: AdminUnitReader) -> AdminDailyUnits:
    units = []
    for row in await repository.list_admin_units():
        raw_tasks = row.get("tasks")
        tasks = (
            [
                AdminDailyTask(
                    task_type=str(task.get("taskType") or ""),
                    task_ref_id=str(task.get("taskRefId") or ""),
                    order=_order(task.get("order")),
                )
                for task in raw_tasks
                if isinstance(task, dict)
            ]
            if isinstance(raw_tasks, list)
            else []
        )
        tasks.sort(key=lambda task: task.order)
        units.append(
            AdminDailyUnit(
                **_catalog_fields(row),
                title=str(row.get("title") or ""),
                order=_order(row.get("order")),
                tasks=tasks,
                tasks_count=len(tasks),
            )
        )
    return AdminDailyUnits(count=len(units), units=units)


async def list_admin_curriculum_sources(
    exams: CurriculumExamCatalog, writing: CurriculumWritingCatalog
) -> AdminCurriculumSources:
    reading, listening, task1, task2 = await asyncio.gather(
        exams.list_curriculum_test_sources("reading"),
        exams.list_curriculum_test_sources("listening"),
        writing.list_curriculum_prompt_sources(1),
        writing.list_curriculum_prompt_sources(2),
    )
    return AdminCurriculumSources(
        sources=CurriculumSources(
            reading=[_exam_source(row) for row in reading],
            listening=[_exam_source(row) for row in listening],
            writing_task1=[
                WritingTask1Source(
                    **_catalog_fields(row),
                    question_topic=_text(row.get("questionTopic")),
                    visual_type=_text(row.get("visualType")),
                )
                for row in task1
            ],
            writing_task2=[
                WritingTask2Source(
                    **_catalog_fields(row),
                    question_topic=_text(row.get("questionTopic")),
                    essay_type=_text(row.get("essayType")),
                )
                for row in task2
            ],
        )
    )
