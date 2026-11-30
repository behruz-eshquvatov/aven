import math
from typing import Any

from app.modules.assignments.application.dtos import (
    IncorrectResultItemDTO,
    ResultBlockDTO,
    ResultEvaluationDTO,
    ResultPassageTimingDTO,
    ResultPayloadSummaryDTO,
    ResultsCenterAnswerDTO,
    ResultsCenterBlockDTO,
    ResultsCenterEvaluationDTO,
    ResultsCenterPayloadDTO,
)
from app.modules.assignments.application.task_attempts import _number, _source_type, _text


def _mapping(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _items(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _nonnegative_int(value: float | None) -> int:
    return math.floor(value + 0.5) if value and value > 0 and math.isfinite(value) else 0


def _answer_fields(item: dict[str, Any]) -> dict[str, Any]:
    answers = (_text(answer)[:120] for answer in _items(item.get("acceptedAnswers")))
    return {
        "section": _source_type(item.get("section")),
        "question_family": _source_type(item.get("questionFamily")),
        "block_type": _source_type(item.get("blockType")),
        "block_id": _text(item.get("blockId")),
        "block_title": _text(item.get("blockTitle"))[:180],
        "question_number": _number(item, "questionNumber"),
        "student_answer": _text(item.get("studentAnswer"))[:240],
        "accepted_answers": [answer for answer in answers if answer][:8],
    }


def _incorrect_items(value: Any) -> list[IncorrectResultItemDTO]:
    return [
        IncorrectResultItemDTO(**_answer_fields(_mapping(entry))) for entry in _items(value)[:60]
    ]


def _evaluation_fields(item: dict[str, Any]) -> dict[str, int]:
    total = _number(item, "totalQuestions") or 0
    correct = _number(item, "correctCount") or 0
    incorrect = _number(item, "incorrectCount")
    percentage = _number(item, "percentage")
    if percentage is None:
        percentage = max(0, min(1, correct / total)) * 100 if total > 0 else 0
    return {
        "total_questions": _nonnegative_int(total),
        "correct_count": _nonnegative_int(correct),
        "incorrect_count": _nonnegative_int(total - correct if incorrect is None else incorrect),
        "percentage": _nonnegative_int(min(100, percentage)),
    }


def _passage_timing(value: Any) -> list[ResultPassageTimingDTO]:
    result = []
    for index, entry in enumerate(_items(value), start=1):
        item = _mapping(entry)
        number = _number(item, "passageNumber")
        if number is None:
            number = index
        if number > 0:
            result.append(
                ResultPassageTimingDTO(
                    passage_number=number,
                    time_spent_seconds=_nonnegative_int(_number(item, "timeSpentSeconds")),
                )
            )
    return result


def _block_fields(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "block_id": _text(item.get("blockId")),
        "section": _source_type(item.get("section")),
        "question_family": _source_type(item.get("questionFamily")),
        "block_type": _source_type(item.get("blockType")),
        "block_title": _text(item.get("blockTitle"))[:180],
        "correct_count": _nonnegative_int(_number(item, "correctCount")),
        "total_questions": _nonnegative_int(_number(item, "totalQuestions")),
        "percentage": _nonnegative_int(_number(item, "percentage")),
    }


def _payload_fields(record: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], list[Any]]:
    payload = _mapping(record.get("payload"))
    submission = _mapping(payload.get("submission"))

    def get_value(key: str) -> Any:
        value = payload.get(key)
        # Express treats empty arrays and objects as present values.
        return value if isinstance(value, (list, dict)) or value else submission.get(key)

    return (
        {
            "route": _text(payload.get("route") or _mapping(payload.get("navigation")).get("to")),
            "practice_key": _source_type(get_value("practiceKey")),
            "part_number": _number(submission, "partNumber"),
            "passage_timing": _passage_timing(get_value("passageTiming")),
        },
        _mapping(get_value("evaluation")),
        _items(get_value("blockResults")),
    )


def summarize_result_payload(record: dict[str, Any]) -> ResultPayloadSummaryDTO:
    fields, evaluation, blocks = _payload_fields(record)
    fields["route"] = fields["route"][:480]
    return ResultPayloadSummaryDTO(
        **fields,
        evaluation=ResultEvaluationDTO(
            **_evaluation_fields(evaluation),
            incorrect_items=_incorrect_items(evaluation.get("incorrectItems")),
        ),
        block_results=[
            ResultBlockDTO(
                **_block_fields(item), incorrect_items=_incorrect_items(item.get("incorrectItems"))
            )
            for entry in blocks[:30]
            if (item := _mapping(entry)) and _text(item.get("blockId"))
        ],
    )


def _center_answers(value: Any) -> list[ResultsCenterAnswerDTO]:
    return [
        ResultsCenterAnswerDTO(**_answer_fields(item), is_correct=bool(item.get("isCorrect")))
        for entry in _items(value)[:80]
        for item in [_mapping(entry)]
    ]


def summarize_results_center_payload(record: dict[str, Any]) -> ResultsCenterPayloadDTO:
    fields, evaluation, blocks = _payload_fields(record)
    fields["route"] = fields["route"][:520]
    payload = _mapping(record.get("payload"))
    analysis = _mapping(payload.get("analysis"))
    diagnosis = analysis.get("diagnosis")
    words = _number(_mapping(payload.get("submission")), "wordsCount")
    band = _number(evaluation, "band")
    return ResultsCenterPayloadDTO(
        **fields,
        words_count=words
        if words is not None
        else _number(_mapping(record.get("score")), "totalWords"),
        evaluation=ResultsCenterEvaluationDTO(
            **_evaluation_fields(evaluation),
            band=max(0, min(9, band)) if band is not None else None,
            answer_items=_center_answers(evaluation.get("answerItems")),
            incorrect_items=_center_answers(evaluation.get("incorrectItems")),
        ),
        block_results=[
            ResultsCenterBlockDTO(
                **_block_fields(item),
                answer_items=_center_answers(item.get("answerItems")),
                incorrect_items=_center_answers(item.get("incorrectItems")),
            )
            for entry in blocks[:40]
            if (item := _mapping(entry)) and _text(item.get("blockId"))
        ],
        analysis_summary=_text(analysis.get("summary"))[:400],
        diagnosis=diagnosis if isinstance(diagnosis, (dict, list)) else {},
        analysis_status=_text(analysis.get("status"))[:40].lower(),
    )
