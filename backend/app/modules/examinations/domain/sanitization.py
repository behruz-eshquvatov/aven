from typing import Any

SENSITIVE_ANSWER_KEYS = {
    "answer",
    "answers",
    "acceptedAnswers",
    "accepted_answers",
    "correctAnswer",
    "correctAnswers",
    "solution",
    "gradingCriteria",
    "scoringMetadata",
    "evaluation",
}


def sanitize_question_dict(question: dict[str, Any]) -> dict[str, Any]:
    """Recursively sanitize a single question dictionary, removing all answer keys and scoring data."""
    if not isinstance(question, dict):
        return question

    sanitized: dict[str, Any] = {}
    for key, value in question.items():
        if key in SENSITIVE_ANSWER_KEYS:
            continue
        if isinstance(value, dict):
            sanitized[key] = sanitize_question_dict(value)
        elif isinstance(value, list):
            sanitized[key] = [
                sanitize_question_dict(item) if isinstance(item, dict) else item for item in value
            ]
        else:
            sanitized[key] = value

    return sanitized


def sanitize_block_doc(block: dict[str, Any]) -> dict[str, Any]:
    """Sanitize a content block dictionary (Listening or Reading), stripping answer keys from all nested questions."""
    if not isinstance(block, dict):
        return block

    sanitized = dict(block)
    for key in SENSITIVE_ANSWER_KEYS:
        sanitized.pop(key, None)

    if "questions" in sanitized and isinstance(sanitized["questions"], list):
        sanitized["questions"] = [
            sanitize_question_dict(q) if isinstance(q, dict) else q for q in sanitized["questions"]
        ]

    return sanitized
