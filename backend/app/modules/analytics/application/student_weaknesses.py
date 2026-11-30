import re
from collections import Counter, defaultdict
from math import isfinite
from typing import Any

FALLBACK_LABEL = "Not enough data"
_LABELS = {
    "matching headings": "Matching Headings",
    "matching information": "Matching Information",
    "matching features": "Matching Features",
    "binary judgement": "Binary Judgement",
    "true false not given": "True / False / Not Given",
    "yes no not given": "Yes / No / Not Given",
    "multiple choice": "Multiple Choice",
    "map labelling": "Map Labelling",
    "map labeling": "Map Labelling",
    "form completion": "Form Completion",
    "sentence completion": "Sentence Completion",
    "summary completion": "Summary Completion",
    "grammar accuracy": "Writing Grammar Accuracy",
    "grammatical range accuracy": "Writing Grammar Accuracy",
    "task achievement": "Task Achievement",
    "task response": "Task Response",
    "coherence cohesion": "Coherence and Cohesion",
    "lexical resource": "Lexical Resource",
}
_OTHER_LABELS = {
    "inference": "Reading Inference",
    "matching": "Matching Questions",
    "gap fill": "Gap-fill Questions",
    "gapfill": "Gap-fill Questions",
    "table": "Table Completion",
    "diagram": "Diagram Labelling",
    "spelling": "Listening Spelling Accuracy",
    "coherence": "Coherence and Cohesion",
    "lexical": "Lexical Resource",
    "vocabulary": "Lexical Resource",
    "grammar": "Writing Grammar Accuracy",
}
_CRITERIA = {
    "taskAchievement": "Task Achievement",
    "taskResponse": "Task Response",
    "coherenceCohesion": "Coherence and Cohesion",
    "lexicalResource": "Lexical Resource",
    "grammaticalRangeAccuracy": "Writing Grammar Accuracy",
}


def _object(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _items(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _number(value: Any) -> float:
    try:
        number = float(value or 0)
    except (TypeError, ValueError, OverflowError):
        return 0
    return number if isfinite(number) else 0


def _label(value: Any, section: str) -> str:
    name = re.sub(r"[_-]+", " ", str(value or ""))
    name = " ".join(re.sub(r"\s+\d+$", "", name).lower().split())
    for needle, label in _LABELS.items():
        if needle in name:
            return label
    if "detail" in name and "inference" not in name:
        return "Listening Detail Questions" if section == "listening" else "Detail Questions"
    for needle, label in _OTHER_LABELS.items():
        if needle in name:
            return label
    return name.title() if name else FALLBACK_LABEL


def _add(counter: Counter[str], label: Any, section: str, count: float = 1) -> None:
    name = _label(label, section)
    if name != FALLBACK_LABEL:
        counter[name] += max(1, count)


def _count_attempt(counter: Counter[str], attempt: dict[str, Any]) -> None:
    task_type = str(attempt.get("taskType") or "")
    section = task_type.split("_", 1)[0]
    payload = _object(attempt.get("payload"))
    evaluation = payload.get("evaluation")
    if not isinstance(evaluation, dict):
        evaluation = _object(_object(payload.get("submission")).get("evaluation"))
    incorrect = _items(evaluation.get("incorrectItems"))
    if incorrect:
        for item in incorrect:
            item = _object(item)
            label = (
                item.get("blockType")
                or item.get("questionFamily")
                or item.get("questionType")
                or item.get("blockTitle")
            )
            _add(
                counter,
                label or attempt.get("taskLabel") or task_type,
                item.get("section") or section,
            )
        return

    misses = _number(_object(attempt.get("score")).get("incorrectCount"))
    if misses <= 0:
        return
    blocks = evaluation.get("blockResults")
    if not isinstance(blocks, list):
        blocks = _items(payload.get("blockResults"))
    if blocks:
        for block in blocks:
            block = _object(block)
            count = _number(block.get("totalQuestions")) - _number(block.get("correctCount"))
            if count > 0:
                label = (
                    block.get("blockType") or block.get("questionFamily") or block.get("blockTitle")
                )
                _add(
                    counter,
                    label or attempt.get("taskLabel") or task_type,
                    block.get("section") or section,
                    count,
                )
        return
    label = (
        payload.get("blockType")
        or payload.get("questionFamily")
        or attempt.get("sourceType")
        or attempt.get("taskLabel")
    )
    _add(counter, label or task_type, section, misses)


def _count_writing(counter: Counter[str], report: dict[str, Any], task_number: int) -> None:
    diagnosis = _object(report.get("diagnosis"))
    fields = {
        "taskIssues": "Task Achievement" if task_number == 1 else "Task Response",
        "coherenceIssues": "Coherence and Cohesion",
        "lexicalIssues": "Lexical Resource",
        "grammarIssues": "Writing Grammar Accuracy",
    }
    for field, label in fields.items():
        issues = _items(diagnosis.get(field))
        if issues:
            _add(counter, label, "writing", len(issues))

    criteria = {key: _number(value) for key, value in _object(report.get("criteriaScores")).items()}
    lowest = min((value for value in criteria.values() if value > 0), default=6)
    if lowest < 6:
        for key, value in criteria.items():
            if value == lowest:
                _add(counter, _CRITERIA.get(key, f"writing_task{task_number}"), "writing")
    for label in _items(report.get("weaknesses"))[:3]:
        _add(counter, label, "writing")


def top_student_weaknesses(
    attempts: list[dict[str, Any]], writing: tuple[list[dict[str, Any]], list[dict[str, Any]]]
) -> dict[str, tuple[str, float]]:
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    for attempt in attempts:
        _count_attempt(counts[str(attempt["studentUserId"])], attempt)
    for task_number, reports in enumerate(writing, 1):
        for report in reports:
            _count_writing(counts[str(report["studentUserId"])], report, task_number)
    return {
        student: min(items.items(), key=lambda item: (-item[1], item[0].casefold()))
        for student, items in counts.items()
        if items
    }
