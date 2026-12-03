from collections.abc import Collection
from typing import Any, Protocol

from app.modules.assignments.application.daily_completion import DailyCompletionError
from app.modules.assignments.application.task_attempts import _number, _source_type

PRACTICE_UNLOCK_BAND = 6.5
PRACTICE_LOCKED_MESSAGE = f"Score band {PRACTICE_UNLOCK_BAND:.1f} or higher on the previous practice task to unlock this one."

_READING_FAMILIES = {
    key: (key,)
    for key in (
        "multiple_choice",
        "binary_judgement",
        "matching",
        "gap_fill",
        "short_answer",
        "diagram_labeling",
    )
}
_READING_ALIASES = {
    "multiple-choice": "multiple_choice",
    "binary-judgement": "binary_judgement",
    "gap-fill": "gap_fill",
    "short-answer-questions": "short_answer",
    "diagram-label-completion": "diagram_labeling",
    "tfng": "binary_judgement",
    "yng": "binary_judgement",
    "headings": "matching",
    "matching-info": "matching",
    "matching-features": "matching",
    "matching-sentence-endings": "matching",
    "multiple-matching": "matching",
    "summary": "gap_fill",
    "sentence-completion": "gap_fill",
    "short-answer": "short_answer",
    "diagram": "diagram_labeling",
}
_LISTENING_FAMILIES = {
    "multiple_choice": ("multiple_choice_single", "multiple_choice_multi"),
    "matching": ("matching",),
    "gap_fill": ("form_completion", "note_completion", "table_completion", "sentence_completion"),
    "map_diagram_labeling": ("map_labeling", "diagram_labeling"),
}
_LISTENING_ALIASES = {
    "multiple-choice": "multiple_choice",
    "gap-fill": "gap_fill",
    "map-diagram-labeling": "map_diagram_labeling",
    "map-diagram": "map_diagram_labeling",
    "map-labeling": "map_diagram_labeling",
    "diagram-labeling": "map_diagram_labeling",
    "map/diagram-labeling": "map_diagram_labeling",
    **{item: family for family, items in _LISTENING_FAMILIES.items() for item in items},
}
_EXAM_SEQUENCES = {
    "reading": {"reading_full", "reading_passage", "reading_question_family"},
    "listening": {
        "listening_full",
        "listening_part",
        "listening_question_family",
        "listening_block",
    },
}


class ExamTaskSequence(Protocol):
    async def list_additional_task_refs(
        self, source: str, families: tuple[str, ...]
    ) -> list[str]: ...


class WritingTaskSequence(Protocol):
    async def list_additional_task_refs(self, task_number: int, task_ref: str) -> list[str]: ...


class AdditionalProgressReader(Protocol):
    async def list_additional_completions(
        self, student_id: str, task_type: str, task_refs: list[str]
    ) -> list[dict[str, Any]]: ...


def resolve_practice_key(task_type: str, payload: Any) -> tuple[str, tuple[str, ...]]:
    if not isinstance(payload, dict):
        return "", ()
    submission = payload.get("submission")
    nested = submission.get("practiceKey") if isinstance(submission, dict) else None
    key = _source_type(payload.get("practiceKey") or nested)
    if task_type == "reading":
        aliases, families = _READING_ALIASES, _READING_FAMILIES
    else:
        aliases, families = _LISTENING_ALIASES, _LISTENING_FAMILIES
    key = aliases.get(key, key)
    return (key, families[key]) if key in families else ("", ())


def has_passing_practice_band(record: dict[str, Any]) -> bool:
    score = record.get("score")
    return isinstance(score, dict) and (_number(score, "band") or 0) >= PRACTICE_UNLOCK_BAND


def practice_statuses(refs: list[str], passed: Collection[str]) -> dict[str, str]:
    statuses: dict[str, str] = {}
    next_available = True
    for ref in dict.fromkeys(refs):
        if not next_available:
            statuses[ref] = "locked"
        elif ref in passed:
            statuses[ref] = "completed"
        else:
            statuses[ref] = "available"
            next_available = False
    return statuses


async def get_additional_statuses(
    attempts: AdditionalProgressReader,
    student_id: str,
    task_type: str,
    source: str,
    refs: list[str],
    practice_key: str = "",
) -> dict[str, str]:
    if not refs:
        return {}
    records = await attempts.list_additional_completions(student_id, task_type, refs)
    passed = {
        record["taskRefId"]
        for record in records
        if _source_type(record.get("sourceType")) == source
        and (
            not practice_key
            or resolve_practice_key(task_type, record.get("payload"))[0] == practice_key
        )
        and has_passing_practice_band(record)
    }
    return practice_statuses(refs, passed)


class AdditionalTaskProgression:
    def __init__(
        self,
        examinations: ExamTaskSequence,
        writing: WritingTaskSequence,
        attempts: AdditionalProgressReader,
    ):
        self.examinations = examinations
        self.writing = writing
        self.attempts = attempts

    async def require_unlocked(
        self, student_id: str, task_type: str, task_ref: str, source: str, payload: Any
    ) -> None:
        writing = task_type in {"writing_task1", "writing_task2"}
        practice_key = ""
        if writing and source == f"{task_type}_extra":
            refs = await self.writing.list_additional_task_refs(
                1 if task_type == "writing_task1" else 2, task_ref
            )
        elif source in _EXAM_SEQUENCES.get(task_type, ()):
            families: tuple[str, ...] = ()
            if source.endswith("_question_family"):
                practice_key, families = resolve_practice_key(task_type, payload)
            refs = await self.examinations.list_additional_task_refs(source, families)
        else:
            return
        if not refs:
            raise DailyCompletionError(404, "Additional task is unavailable or not published.")
        if task_ref not in refs:
            raise DailyCompletionError(
                404, "Additional task is not part of the active progression sequence."
            )
        statuses = await get_additional_statuses(
            self.attempts, student_id, task_type, source, refs, practice_key
        )
        if statuses[task_ref] == "locked":
            raise DailyCompletionError(403, PRACTICE_LOCKED_MESSAGE)
