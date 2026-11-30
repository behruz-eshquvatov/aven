from app.modules.writing.domain.entities import CriteriaScores, WritingTaskType
from app.modules.writing.domain.exceptions import InvalidEvaluatorResponseException


def is_valid_ielts_band(score: float | None) -> bool:
    """Validate that score is within [0.0, 9.0] and an exact increment of 0.5."""
    if score is None:
        return False
    if not (0.0 <= score <= 9.0):
        return False
    # Check if (score * 2) is effectively an integer
    doubled = round(score * 2, 4)
    return abs(doubled - round(doubled)) < 1e-4


def round_ielts_band(raw_score: float) -> float:
    """
    Round band score according to authoritative Cambridge IELTS rules.

    Given average A:
    Let F = A - floor(A).
    - F < 0.25 -> round down to floor(A).0
    - 0.25 <= F < 0.75 -> round to floor(A).5
    - F >= 0.75 -> round up to floor(A) + 1.0
    """
    val = round(raw_score, 4)
    integer_part = int(val)
    fractional_part = round(val - integer_part, 4)

    if fractional_part < 0.25:
        rounded_fraction = 0.0
    elif fractional_part < 0.75:
        rounded_fraction = 0.5
    else:
        rounded_fraction = 1.0

    return float(min(9.0, max(0.0, integer_part + rounded_fraction)))


def calculate_writing_task_band(
    criteria_scores: CriteriaScores,
    task_type: WritingTaskType,
) -> float:
    """
    Calculate the authoritative task band score from the 4 assessment criteria.

    All 4 criteria carry equal 25% weight for the individual task.
    """
    if task_type in (WritingTaskType.TASK_1, WritingTaskType.TASK_1_GT):
        c1 = criteria_scores.task_achievement
        c1_name = "task_achievement"
    else:
        c1 = criteria_scores.task_response
        c1_name = "task_response"

    if c1 is None:
        raise InvalidEvaluatorResponseException(
            f"Criterion '{c1_name}' is required for task type '{task_type.value}'."
        )

    c2 = criteria_scores.coherence_cohesion
    c3 = criteria_scores.lexical_resource
    c4 = criteria_scores.grammatical_range_accuracy

    for name, val in [
        (c1_name, c1),
        ("coherence_cohesion", c2),
        ("lexical_resource", c3),
        ("grammatical_range_accuracy", c4),
    ]:
        if not is_valid_ielts_band(val):
            raise InvalidEvaluatorResponseException(
                f"Criterion '{name}' score '{val}' is invalid. Must be in [0.0, 9.0] in 0.5 increments."
            )

    raw_average = (c1 + c2 + c3 + c4) / 4.0
    return round_ielts_band(raw_average)


def calculate_overall_writing_band(task1_band: float, task2_band: float) -> float:
    """
    Calculate combined IELTS Writing Band combining Task 1 and Task 2.

    Formula: Task 1 weighs 1/3, Task 2 weighs 2/3.
    Writing Band = IELTS_Round((Task1 * 1/3) + (Task2 * 2/3))
    """
    if not (is_valid_ielts_band(task1_band) and is_valid_ielts_band(task2_band)):
        raise ValueError("Task 1 and Task 2 bands must be valid IELTS band scores [0.0, 9.0].")

    weighted_score = (task1_band * (1.0 / 3.0)) + (task2_band * (2.0 / 3.0))
    return round_ielts_band(weighted_score)
