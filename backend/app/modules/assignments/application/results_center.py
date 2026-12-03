import asyncio
import re
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, Protocol
from urllib.parse import unquote

from app.modules.assignments.application.dtos import (
    ResultHistoryFilterDTO,
    ResultsCenterActiveAttemptDTO,
    ResultsCenterAttemptDetailDTO,
    ResultsCenterAttemptDTO,
    ResultsCenterAttemptReferenceDTO,
    ResultsCenterDetailSummaryDTO,
    ResultsCenterDTO,
    ResultsCenterGroupAttemptsDTO,
    ResultsCenterGroupDTO,
    ResultsCenterNavigationDTO,
    ResultsCenterTaskDTO,
    ResultsCenterWeakAreaDTO,
    TaskAttemptSummaryDTO,
    WritingResultRedirectDTO,
)
from app.modules.assignments.application.interfaces import StudentTaskAttemptRepository
from app.modules.assignments.application.result_history import (
    HistoryGroup,
    InvalidTaskResultQuery,
    TaskResultNotFound,
    _group,
    _readable,
    _title,
)
from app.modules.assignments.application.result_payload import (
    _mapping,
    summarize_results_center_payload,
)
from app.modules.assignments.application.task_attempts import (
    _encode_result_component,
    _number,
    _result_detail,
    _source_type,
    _summarize,
    _text,
    _writing_analysis_id,
    result_group_source,
    result_task_mode,
)
from app.modules.writing.public import LegacyWritingAnalysisDTO

FILTER_LABELS = {
    "all": "ALL",
    "writing_task1": "WRITING T1",
    "writing_task2": "WRITING T2",
    "reading_full_test": "READING FULL TESTS",
    "listening_full_test": "LISTENING FULL TESTS",
    "part_by_part": "PART BY PART",
    "question_type_task": "QUESTION TYPE TASKS",
    "reading_question_task": "Reading Question Task",
    "listening_question_task": "Listening Question Task",
}
FILTER_ALIASES = {
    "reading_full": "reading_full_test",
    "listening_full": "listening_full_test",
    "listening_part": "part_by_part",
    "reading_question": "reading_question_task",
    "listening_question": "listening_question_task",
}
QUESTION_CATEGORIES = {"reading_question_task", "listening_question_task"}
GROUP_TASK_TYPES = {
    "reading_full_test": "reading",
    "reading_question_task": "reading",
    "listening_full_test": "listening",
    "listening_question_task": "listening",
    "writing_task1": "writing_task1",
    "writing_task2": "writing_task2",
}
EPOCH = "1970-01-01T00:00:00.000Z"


class ExamResultMetadata(Protocol):
    async def get_result_metadata(self, kind: str, ids: set[str]) -> dict[str, dict[str, Any]]: ...

    def listening_band(self, correct_count: int, total_questions: int) -> float: ...


class WritingResultMetadata(Protocol):
    async def get_result_metadata(
        self, ids: set[str], *, task_number: int
    ) -> dict[str, dict[str, str]]: ...


class WritingAnalysisLookup(Protocol):
    async def get_for_student(
        self, task_type: str, analysis_id: str, student_id: str, student_email: str
    ) -> LegacyWritingAnalysisDTO | None: ...


@dataclass
class CenterAttempt:
    summary: TaskAttemptSummaryDTO
    record: dict[str, Any]
    group: HistoryGroup
    category: str
    group_id: str

    @property
    def is_listening_part(self) -> bool:
        return (
            self.category == "listening_question_task"
            and self.group.catalog_kind == "listening_test"
        )


def _center_attempt(record: dict[str, Any]) -> CenterAttempt:
    summary = _summarize(record)
    summary.task_ref_id = summary.task_ref_id[:200]
    summary.source_type = _source_type(_text(record.get("sourceType"))[:120])
    if not summary.task_type:
        group = _group(summary, "question", "question_type_task", record)
        group.catalog_kind = "reading_passage"
        group.catalog_id = ""
        category = "reading_question_task"
        group.source = summary.source_type or "question_type_task"
    else:
        mode = result_task_mode(summary)
        source = (
            summary.source_type or "question_type_task"
            if mode == "question"
            else result_group_source(summary, mode)
        )
        group = _group(summary, mode, source, record)
        category = {
            "full": f"{summary.task_type}_full_test",
            "question": f"{summary.task_type}_question_task",
            "writing": summary.task_type,
        }[mode]
    group_id = f"{category}::{group.source[:120]}::{summary.task_ref_id}"
    return CenterAttempt(summary, record, group, category, group_id)


def _task_info(attempt: CenterAttempt, doc: dict[str, Any]) -> ResultsCenterTaskDTO:
    item, group = attempt.summary, attempt.group
    title = _text(doc.get("title"))
    family = _text(doc.get("questionFamily"))
    kind = group.catalog_kind
    meta: dict[str, str | float | None]
    if group.mode == "writing":
        title = _text(doc.get("questionTopic"))
        type_field = "visualType" if item.task_type == "writing_task1" else "essayType"
        meta = {"questionTopic": title[:300], type_field: _source_type(doc.get(type_field))}
        display = _title(group, (title or item.task_label or item.task_ref_id)[:280], "")
    elif group.mode == "full":
        meta = {"testTitle": title[:220], "module": _text(doc.get("module"))[:120]}
        display_title = title
        if kind == "reading_test":
            book, test = _number(doc, "book"), _number(doc, "test")
            meta.update(book=book, test=test)
            if not title and book is not None and test is not None:
                display_title = f"Cambridge {book:g} Test {test:g}"
        else:
            meta["section"] = _text(doc.get("section"))[:120]
        display = _title(group, (display_title or item.task_label or item.task_ref_id)[:240], "")
    elif kind == "reading_passage":
        meta = {"passageTitle": title[:220], "questionFamily": _readable(group.practice_key, "")}
        display = _title(group, title, "")
    elif attempt.is_listening_part:
        meta = {
            "testId": group.catalog_id,
            "testTitle": title[:220],
            "partNumber": group.part_number,
        }
        display = _title(group, title or group.catalog_id, "")
    else:
        meta = {
            "blockTitle": title[:220],
            "blockType": _source_type(doc.get("blockType")),
            "questionFamily": _source_type(family or group.practice_key),
        }
        display = _title(group, title, family)
    return ResultsCenterTaskDTO(
        task_group_id=attempt.group_id,
        task_category=attempt.category,
        task_category_label=FILTER_LABELS[attempt.category],
        task_type=item.task_type,
        task_ref_id=item.task_ref_id,
        source_type=group.source,
        readable_title=display,
        task_mode=group.mode,
        task_meta=meta,
    )


def _navigation(
    attempt: CenterAttempt, number: int, analysis_id: str
) -> ResultsCenterNavigationDTO:
    encode = _encode_result_component
    task_ref = encode(attempt.summary.task_ref_id)
    if attempt.group.mode == "writing":
        task_name = f"writingTask{attempt.summary.task_type[-1]}"
        route = f"/student/tests/{task_name}/result?set={task_ref}"
        if analysis_id:
            route += f"&analysisId={encode(analysis_id)}"
        return ResultsCenterNavigationDTO(
            type="writing_redirect", route=route, analysis_id=analysis_id
        )

    domain = "reading" if attempt.summary.task_type == "reading" else "listening"
    source = encode(attempt.group.source[:120])
    group_id = encode(attempt.group_id[:420])
    route = (
        f"/student/results/{domain}/{attempt.group.mode}/{task_ref}/attempt-{number}"
        f"?sourceType={source}&taskGroupId={group_id}"
    )
    return ResultsCenterNavigationDTO(type="results_history", route=route, analysis_id="")


def _serialize_attempt(
    attempt: CenterAttempt,
    task: ResultsCenterTaskDTO,
    number: int,
    examinations: ExamResultMetadata,
    part_total: int | None,
) -> ResultsCenterAttemptDTO:
    item, record = attempt.summary, attempt.record
    analysis_id = (
        _writing_analysis_id(record, item.task_type)[:200] if task.task_mode == "writing" else ""
    )
    original_number = _number(record, "attemptNumber")
    score = item.score
    payload_summary = summarize_results_center_payload(record)
    if (
        part_total
        and payload_summary.block_results
        and score.total_questions
        and score.total_questions < part_total
        and score.correct_count is not None
    ):
        correct = min(part_total, max(0, int(score.correct_count)))
        corrected = {
            "total_questions": part_total,
            "correct_count": correct,
            "incorrect_count": part_total - correct,
            "percentage": round(correct / part_total * 100),
            "band": examinations.listening_band(correct, part_total),
        }
        score = score.model_copy(update=corrected)
        payload_summary.evaluation = payload_summary.evaluation.model_copy(update=corrected)
    return ResultsCenterAttemptDTO(
        **task.model_dump(),
        attempt_id=item.id.strip()[:200],
        original_source_type=item.source_type,
        attempt_category=item.attempt_category,
        status=item.status[:40],
        attempt_number=original_number if original_number is not None else 1,
        group_attempt_number=number,
        submit_reason=item.submit_reason[:80],
        force_reason=item.force_reason[:240],
        is_auto_submitted=item.is_auto_submitted,
        submitted_at=item.submitted_at,
        total_time_spent_seconds=item.total_time_spent_seconds,
        total_time_spent_label=item.total_time_spent_label,
        score=score,
        score_label=_result_detail(score),
        payload_summary=payload_summary,
        analysis_id=analysis_id,
        source_refs=_mapping(record.get("sourceRefs")),
        navigation=_navigation(attempt, number, analysis_id),
    )


def _parse_group_id(value: str) -> tuple[str, str, str, str]:
    decoded = value.strip()
    if not decoded:
        raise InvalidTaskResultQuery("`taskGroupId` is required.")
    # Express decodes the path segment and then tries a second decode for older links.
    if not re.search(r"%(?![0-9a-fA-F]{2})", decoded):
        try:
            decoded = unquote(decoded, errors="strict")
        except UnicodeDecodeError:
            pass
    parts = decoded.split("::", 2)
    if len(parts) != 3:
        raise InvalidTaskResultQuery("Invalid taskGroupId.")
    category, source, task_ref = parts
    category = category.strip()[:80].lower()
    source = source.strip()[:120].lower()
    task_ref = task_ref.strip()[:200]
    task_type = GROUP_TASK_TYPES.get(category)
    if not task_type or not source or not task_ref:
        raise InvalidTaskResultQuery("Invalid taskGroupId.")
    return category, source, task_ref, task_type


def _select_attempt(
    group: ResultsCenterGroupAttemptsDTO, attempt_ref: str
) -> ResultsCenterAttemptDTO:
    ref = _text(attempt_ref)[:120]
    if not ref:
        return group.latest_attempt
    slug = re.fullmatch(r"attempt-([0-9]+)", ref, re.IGNORECASE)
    if slug or re.fullmatch(r"[1-9][0-9]*", ref):
        number = int(slug[1] if slug else ref)
        if not number:
            return group.latest_attempt
        return next(
            (
                item
                for item in group.attempts
                if number in (item.group_attempt_number, item.attempt_number)
            ),
            group.latest_attempt,
        )
    return next((item for item in group.attempts if item.attempt_id == ref), group.latest_attempt)


class ResultsCenter:
    def __init__(
        self,
        repository: StudentTaskAttemptRepository,
        examinations: ExamResultMetadata,
        writing: WritingResultMetadata,
    ):
        self.repository = repository
        self.examinations = examinations
        self.writing = writing

    async def list_groups(self, student_id: str, category: str | None) -> ResultsCenterDTO:
        active = _text(category)[:80].lower()
        active = FILTER_ALIASES.get(active, active)
        if active not in FILTER_LABELS:
            active = "all"
        groups: dict[str, list[CenterAttempt]] = defaultdict(list)
        async for record in self.repository.iter_results_center_records(student_id):
            attempt = _center_attempt(record)
            groups[attempt.group_id].append(attempt)

        counts = dict.fromkeys(FILTER_LABELS, 0)
        counts["all"] = len(groups)
        selected = []
        for group in groups.values():
            first = group[0]
            keys = {first.category, "all"}
            counts[first.category] += 1
            if first.category in QUESTION_CATEGORIES:
                counts["question_type_task"] += 1
                keys.add("question_type_task")
            if first.is_listening_part:
                counts["part_by_part"] += 1
                keys.add("part_by_part")
            if active in keys:
                selected.append(group)

        metadata = await self._catalog_lookup(attempt for group in selected for attempt in group)
        result = [self._serialize_group(group, metadata) for group in selected]
        result.sort(key=lambda group: group.latest_submitted_at or EPOCH, reverse=True)
        return ResultsCenterDTO(
            active_filter=active,
            filters=[
                ResultHistoryFilterDTO(key=key, label=label, count=counts[key])
                for key, label in FILTER_LABELS.items()
            ],
            count=len(result),
            groups=result,
        )

    async def list_group_attempts(
        self, student_id: str, group_id: str, sort: str | None
    ) -> ResultsCenterGroupAttemptsDTO:
        category, source, task_ref, task_type = _parse_group_id(group_id)
        group = []
        found_task = False
        async for record in self.repository.iter_results_center_records(
            student_id, task=(task_type, task_ref)
        ):
            found_task = True
            attempt = _center_attempt(record)
            if attempt.category == category and attempt.group.source == source:
                group.append(attempt)
        if not found_task:
            raise TaskResultNotFound("No completed attempts were found for this task group.")
        if not group:
            raise TaskResultNotFound(
                "No completed attempts were found for this specific task source."
            )

        metadata = await self._catalog_lookup(group)
        summary = self._serialize_group(group, metadata)
        result = ResultsCenterGroupAttemptsDTO.model_validate(summary.model_dump())
        if _text(sort)[:12].lower() == "asc":
            result.attempts = list(reversed(result.attempts))
        return result

    async def get_group_attempt_detail(
        self,
        student_id: str,
        student_email: str,
        task_group_id: str,
        attempt_ref: str,
        writing_analysis: WritingAnalysisLookup,
        *,
        exact_id: bool = False,
    ) -> ResultsCenterAttemptDetailDTO:
        group = await self.list_group_attempts(student_id, task_group_id, None)
        if exact_id:
            active = next((item for item in group.attempts if item.attempt_id == attempt_ref), None)
            if active is None:
                raise TaskResultNotFound("Attempt not found.")
        else:
            active = _select_attempt(group, attempt_ref)
        payload = active.payload_summary
        errors = Counter(
            _readable(
                (item.question_family or item.block_type or item.block_title)[:120],
                "Unknown Question Type",
            )
            for item in payload.evaluation.incorrect_items
        )
        analysis = (
            await writing_analysis.get_for_student(
                active.task_type, active.analysis_id, student_id, student_email
            )
            if active.task_mode == "writing" and active.analysis_id
            else None
        )
        return ResultsCenterAttemptDetailDTO(
            **group.model_dump(),
            active_attempt_ref=ResultsCenterAttemptReferenceDTO(
                attempt_id=active.attempt_id,
                group_attempt_number=active.group_attempt_number,
                attempt_number=active.attempt_number or 1,
            ),
            active_attempt=ResultsCenterActiveAttemptDTO(
                **active.model_dump(), writing_analysis=analysis
            ),
            detail_summary=ResultsCenterDetailSummaryDTO(
                evaluation=payload.evaluation,
                passage_timing=payload.passage_timing,
                block_results=payload.block_results,
                weak_areas=[
                    ResultsCenterWeakAreaDTO(label=label, incorrect_count=count)
                    for label, count in errors.most_common(8)
                ],
            ),
        )

    async def get_writing_redirect(
        self, student_id: str, task_group_id: str, attempt_ref: str
    ) -> WritingResultRedirectDTO:
        group = await self.list_group_attempts(student_id, task_group_id, None)
        if group.task_mode != "writing":
            raise InvalidTaskResultQuery(
                "Writing redirect is only available for writing task groups."
            )
        attempt = _select_attempt(group, attempt_ref)
        return WritingResultRedirectDTO(
            task_group_id=group.task_group_id,
            task_category=group.task_category,
            task_ref_id=group.task_ref_id,
            attempt_id=attempt.attempt_id,
            group_attempt_number=attempt.group_attempt_number,
            analysis_id=attempt.analysis_id,
            route=attempt.navigation.route,
        )

    async def _catalog_lookup(
        self, attempts: Iterable[CenterAttempt]
    ) -> dict[str, dict[str, dict[str, Any]]]:
        ids: dict[str, set[str]] = defaultdict(set)
        for attempt in attempts:
            if attempt.group.catalog_id:
                ids[attempt.group.catalog_kind].add(attempt.group.catalog_id)
        docs = await asyncio.gather(*(self._metadata(kind, refs) for kind, refs in ids.items()))
        return dict(zip(ids, docs, strict=True))

    async def _metadata(self, kind: str, refs: set[str]) -> dict[str, dict[str, Any]]:
        if kind.startswith("writing_"):
            return await self.writing.get_result_metadata(refs, task_number=int(kind[-1]))
        return await self.examinations.get_result_metadata(kind, refs)

    def _serialize_group(
        self, group: list[CenterAttempt], metadata: dict[str, dict[str, dict[str, Any]]]
    ) -> ResultsCenterGroupDTO:
        def task_for(attempt: CenterAttempt) -> ResultsCenterTaskDTO:
            doc = metadata.get(attempt.group.catalog_kind, {}).get(attempt.group.catalog_id, {})
            return _task_info(attempt, doc)

        task = task_for(group[0])
        first = group[0]
        part_total = None
        if first.is_listening_part:
            doc = metadata.get(first.group.catalog_kind, {}).get(first.group.catalog_id, {})
            if first.group.part_number is not None:
                part_total = doc.get("partQuestionCounts", {}).get(f"{first.group.part_number:g}")
        ordered = sorted(
            group,
            key=lambda attempt: (attempt.summary.submitted_at or EPOCH, attempt.summary.id),
            reverse=True,
        )
        attempts = [
            _serialize_attempt(attempt, task_for(attempt), number, self.examinations, part_total)
            for number, attempt in zip(range(len(ordered), 0, -1), ordered, strict=True)
        ]
        latest = attempts[0]
        daily = sum(item.attempt_category == "daily" for item in attempts)
        return ResultsCenterGroupDTO(
            **task.model_dump(),
            attempt_count=len(attempts),
            attempt_category_breakdown={"daily": daily, "additional": len(attempts) - daily},
            latest_attempt=latest,
            latest_score=latest.score,
            latest_score_label=latest.score_label,
            latest_time_spent_seconds=latest.total_time_spent_seconds,
            latest_submitted_at=latest.submitted_at,
            navigation=latest.navigation,
            attempts=attempts,
        )
