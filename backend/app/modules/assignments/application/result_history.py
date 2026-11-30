import asyncio
import re
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any, Protocol

from app.modules.assignments.application.dtos import (
    ResultHistoryAttemptDTO,
    ResultHistoryDTO,
    ResultHistoryFilterDTO,
    ResultHistoryGroupDTO,
    TaskAttemptSummaryDTO,
    TaskResultAttemptDTO,
    TaskResultDetailDTO,
    TaskResultMetadataDTO,
)
from app.modules.assignments.application.interfaces import StudentTaskAttemptRepository
from app.modules.assignments.application.result_payload import summarize_result_payload
from app.modules.assignments.application.task_attempts import (
    TASK_TYPES,
    _choice,
    _positive_int,
    _result_detail,
    _result_link,
    _source_type,
    _summarize,
    _text,
    _writing_analysis_id,
    result_group_source,
    result_task_mode,
)

CATEGORY_LABELS = {
    "all": "ALL",
    "writing_task1": "WRITING T1",
    "writing_task2": "WRITING T2",
    "reading_full": "READING FULL TESTS",
    "listening_full": "LISTENING FULL TESTS",
    "reading_question": "ALL",
    "listening_question": "ALL",
}


class ExamResultCatalog(Protocol):
    async def get_result_titles(self, kind: str, ids: set[str]) -> dict[str, tuple[str, str]]: ...


class WritingResultCatalog(Protocol):
    async def get_result_topics(self, ids: set[str], *, task_number: int) -> dict[str, str]: ...


class InvalidTaskResultQuery(ValueError):
    pass


class TaskResultNotFound(LookupError):
    pass


@dataclass
class HistoryGroup:
    latest: TaskAttemptSummaryDTO
    mode: str
    source: str
    category: str
    catalog_kind: str
    catalog_id: str
    part_number: int | None
    practice_key: str
    count: int = 0
    preview: list[ResultHistoryAttemptDTO] = field(default_factory=list)


def _group(
    item: TaskAttemptSummaryDTO, mode: str, source: str, record: dict[str, Any]
) -> HistoryGroup:
    category = item.task_type if mode == "writing" else f"{item.task_type}_{mode}"
    catalog_id = item.task_ref_id
    part_number = None
    if mode == "writing":
        kind = item.task_type
    elif mode == "full":
        kind = f"{item.task_type}_test"
    elif item.task_type == "reading":
        kind = "reading_passage"
    elif source == "listening_part" or "::part:" in catalog_id:
        kind = "listening_test"
        match = re.fullmatch(r"(.*)::part:([0-9]+)", catalog_id, re.IGNORECASE)
        if match:
            catalog_id = match[1].strip()
            part_number = int(match[2]) or None
    else:
        kind = "listening_block"

    payload = record.get("payload")
    payload = payload if isinstance(payload, dict) else {}
    submission = payload.get("submission")
    fallback = submission.get("practiceKey") if isinstance(submission, dict) else None
    practice_key = re.sub(r"\s+", "_", _text(payload.get("practiceKey") or fallback).lower())[:120]
    return HistoryGroup(item, mode, source, category, kind, catalog_id, part_number, practice_key)


def _title(group: HistoryGroup, catalog_title: str, catalog_family: str) -> str:
    item = group.latest
    kind = group.catalog_kind
    title = _text(catalog_title or item.task_label or group.catalog_id or item.task_ref_id)
    if group.mode == "writing":
        return f"Writing Task {item.task_type[-1]} - {title[:320]}"
    if group.mode == "full":
        return f"{item.task_type.title()} Full Test - {title[:280]}"
    title = title[:220]
    if kind == "reading_passage":
        if item.source_type == "reading_question_family":
            family = _readable(group.practice_key, "Question Family")
            return f"Reading Question Task - {family} - {title}"
        return f"Reading Question Task - {title}"
    if kind == "listening_test":
        part = f"Part {group.part_number}" if group.part_number else "Part"
        return f"Listening Question Task - {part} - {title}"
    family = _readable(_text(catalog_family or group.practice_key)[:120], "Question Type")
    return f"Listening Question Task - {family} - {title}"


def _readable(value: str, fallback: str) -> str:
    normalized = re.sub(r"[_\s-]+", " ", value).strip()
    if not value:
        return fallback
    return re.sub(r"\b[a-zA-Z0-9_]", lambda match: match[0].upper(), normalized, flags=re.ASCII)


def _attempt_preview(
    item: TaskAttemptSummaryDTO, record: dict[str, Any], *, is_latest: bool
) -> ResultHistoryAttemptDTO:
    return ResultHistoryAttemptDTO(
        attempt_number=max(1, item.attempt_number),
        score_label=_result_detail(item.score),
        submitted_at=item.submitted_at,
        total_time_spent_seconds=item.total_time_spent_seconds,
        total_time_spent_label=item.total_time_spent_label,
        to=_result_link(item, record),
        analysis_id=_writing_analysis_id(record, item.task_type)
        if item.task_type.startswith("writing_")
        else "",
        is_latest=is_latest,
    )


class StudentTaskResults:
    def __init__(
        self,
        repository: StudentTaskAttemptRepository,
        examinations: ExamResultCatalog,
        writing: WritingResultCatalog,
    ):
        self.repository = repository
        self.examinations = examinations
        self.writing = writing

    async def get_history(self, student_id: str, category: str | None) -> ResultHistoryDTO:
        active = _text(category).lower()
        if active not in CATEGORY_LABELS:
            active = "all"

        groups: dict[str, HistoryGroup] = {}
        async for record in self.repository.iter_completed(student_id):
            item = _summarize(record)
            if not item.task_type or not item.task_ref_id:
                continue
            mode = result_task_mode(item)
            source = result_group_source(item, mode)
            key = f"{item.task_type}::{source}::{item.task_ref_id}"
            group = groups.get(key)
            if group is None:
                group = groups[key] = _group(item, mode, source, record)
            group.count += 1
            if len(group.preview) < 5:
                group.preview.append(_attempt_preview(item, record, is_latest=group.count == 1))

        counts = dict.fromkeys(CATEGORY_LABELS, 0)
        counts["all"] = len(groups)
        selected = []
        for key, group in groups.items():
            counts[group.category] += 1
            if active == "all" or group.category == active:
                selected.append((key, group))
        selected.sort(
            key=lambda pair: pair[1].latest.submitted_at or "1970-01-01T00:00:00.000Z",
            reverse=True,
        )

        titles = await self._catalog_titles(group for _, group in selected)
        result = []
        for key, group in selected:
            item = group.latest
            latest = group.preview[0]
            title, family = titles.get(group.catalog_kind, {}).get(group.catalog_id, ("", ""))
            result.append(
                ResultHistoryGroupDTO(
                    key=key,
                    task_type=item.task_type,
                    task_ref_id=item.task_ref_id,
                    source_type=group.source,
                    category=group.category,
                    category_label=CATEGORY_LABELS[group.category],
                    task_mode=group.mode,
                    title=_title(group, title, family),
                    attempts_count=group.count,
                    latest_attempt_number=latest.attempt_number,
                    latest_score_label=latest.score_label,
                    latest_submitted_at=latest.submitted_at,
                    latest_time_spent_seconds=latest.total_time_spent_seconds,
                    latest_time_spent_label=latest.total_time_spent_label,
                    latest_band=item.score.band or 0,
                    latest_percentage=item.score.percentage or 0,
                    open_latest_to=latest.to,
                    attempts_preview=group.preview,
                )
            )
        return ResultHistoryDTO(
            active_category=active,
            filters=[
                ResultHistoryFilterDTO(key=key, label=label, count=counts[key])
                for key, label in CATEGORY_LABELS.items()
            ],
            count=len(result),
            groups=result,
        )

    async def get_task_detail(
        self,
        student_id: str,
        task_type: str | None,
        task_ref_id: str | None,
        source_type: str | None,
        attempt_number: str | None,
    ) -> TaskResultDetailDTO:
        task_type = _choice(task_type, TASK_TYPES)
        task_ref_id = _text(task_ref_id)
        if not task_type or not task_ref_id:
            raise InvalidTaskResultQuery("`taskType` and `taskRefId` are required.")

        source_filter = _source_type(source_type)
        selected = []
        found_task = False
        async for record in self.repository.iter_completed_for_task(
            student_id, task_type, task_ref_id
        ):
            found_task = True
            item = _summarize(record)
            mode = result_task_mode(item)
            source = result_group_source(item, mode)
            if not source_filter or source == source_filter:
                selected.append((_group(item, mode, source, record), record))
        if not found_task:
            raise TaskResultNotFound("No completed attempts were found for this task.")
        if not selected:
            raise TaskResultNotFound(
                "No completed attempts were found for the selected task source."
            )

        titles = await self._catalog_titles(group for group, _ in selected)
        attempts = []
        for group, record in selected:
            item = group.latest
            title, family = titles.get(group.catalog_kind, {}).get(group.catalog_id, ("", ""))
            base_title = _title(group, title, family)
            preview = _attempt_preview(item, record, is_latest=not attempts)
            attempt_label = str(preview.attempt_number).removesuffix(".0")
            attempts.append(
                TaskResultAttemptDTO(
                    **item.model_dump(exclude={"attempt_number"}),
                    attempt_number=preview.attempt_number,
                    title=f"{base_title} - Attempt {attempt_label}",
                    base_title=base_title,
                    score_label=preview.score_label,
                    category=group.category,
                    group_source_type=group.source,
                    payload_summary=summarize_result_payload(record),
                    to=preview.to,
                    analysis_id=preview.analysis_id,
                )
            )

        latest = attempts[0]
        requested = _positive_int(attempt_number, 0)
        active = next(
            (attempt for attempt in attempts if attempt.attempt_number == requested), latest
        )
        return TaskResultDetailDTO(
            task=TaskResultMetadataDTO(
                task_type=task_type,
                task_ref_id=task_ref_id,
                source_type=latest.group_source_type,
                category=latest.category,
                category_label=CATEGORY_LABELS[latest.category],
                task_mode=selected[0][0].mode,
                title=latest.base_title,
                attempts_count=len(attempts),
                latest_attempt_number=latest.attempt_number,
                latest_submitted_at=latest.submitted_at,
                latest_score_label=latest.score_label,
            ),
            active_attempt_number=active.attempt_number,
            active_attempt=active,
            attempts=attempts,
        )

    async def _catalog_titles(
        self, groups: Iterable[HistoryGroup]
    ) -> dict[str, dict[str, tuple[str, str]]]:
        ids: dict[str, set[str]] = defaultdict(set)
        for group in groups:
            if group.catalog_id:
                ids[group.catalog_kind].add(group.catalog_id)
        catalogs = await asyncio.gather(
            *(self._catalog(kind, references) for kind, references in ids.items())
        )
        return dict(zip(ids, catalogs, strict=True))

    async def _catalog(self, kind: str, ids: set[str]) -> dict[str, tuple[str, str]]:
        if kind.startswith("writing_"):
            topics = await self.writing.get_result_topics(ids, task_number=int(kind[-1]))
            return {item_id: (title, "") for item_id, title in topics.items()}
        return await self.examinations.get_result_titles(kind, ids)
