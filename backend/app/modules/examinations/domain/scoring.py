import re
from typing import Any

from app.modules.examinations.domain.entities import (
    ExaminationEvaluation,
    QuestionResultItem,
    QuestionSnapshotItem,
    SectionType,
)

LISTENING_BAND_THRESHOLDS: list[tuple[int, float]] = [
    (39, 9.0),
    (37, 8.5),
    (35, 8.0),
    (32, 7.5),
    (30, 7.0),
    (26, 6.5),
    (23, 6.0),
    (18, 5.5),
    (16, 5.0),
    (13, 4.5),
    (11, 4.0),
    (8, 3.5),
    (6, 3.0),
    (4, 2.5),
]

ACADEMIC_READING_BAND_THRESHOLDS: list[tuple[int, float]] = [
    (39, 9.0),
    (37, 8.5),
    (35, 8.0),
    (33, 7.5),
    (30, 7.0),
    (27, 6.5),
    (23, 6.0),
    (19, 5.5),
    (15, 5.0),
    (13, 4.5),
    (10, 4.0),
    (8, 3.5),
    (6, 3.0),
    (4, 2.5),
]

GENERAL_TRAINING_READING_BAND_THRESHOLDS: list[tuple[int, float]] = [
    (40, 9.0),
    (39, 8.5),
    (37, 8.0),
    (36, 7.5),
    (34, 7.0),
    (32, 6.5),
    (30, 6.0),
    (27, 5.5),
    (23, 5.0),
    (19, 4.5),
    (15, 4.0),
    (12, 3.5),
    (9, 3.0),
    (6, 2.5),
    (4, 2.0),
]


def normalize_text(text: Any) -> str:
    """Normalize text by trimming, collapsing spaces, and lowercasing."""
    if text is None:
        return ""
    if not isinstance(text, str):
        text = str(text)
    # Collapse multiple whitespaces/tabs/newlines into a single space
    cleaned = re.sub(r"\s+", " ", text.strip())
    return cleaned.lower()


def count_words(text: str) -> int:
    """Count words in a normalized or raw text string."""
    tokens = [token for token in re.split(r"\s+", text.strip()) if token]
    return len(tokens)


def normalize_binary_judgement(val: str) -> str:
    """Normalize True/False/Not Given or Yes/No/Not Given answers."""
    cleaned = normalize_text(val)
    if cleaned in {"t", "true"}:
        return "true"
    if cleaned in {"f", "false"}:
        return "false"
    if cleaned in {"ng", "not given", "notgiven"}:
        return "not given"
    if cleaned in {"y", "yes"}:
        return "yes"
    if cleaned in {"n", "no"}:
        return "no"
    return cleaned


def is_answer_correct(
    student_answer: Any,
    accepted_answers: list[str],
    block_type: str = "",
    question_family: str = "",
    max_words: int | None = None,
) -> bool:
    """Objectively evaluate whether a student's answer is correct against accepted answers."""
    if not accepted_answers:
        return False

    # Normalize accepted answers
    norm_accepted = [normalize_text(a) for a in accepted_answers if a is not None]
    if not norm_accepted:
        return False

    # Multi-answer selection check (e.g. student passed list of choices)
    if isinstance(student_answer, (list, set, tuple)):
        student_tokens = [normalize_text(t) for t in student_answer if t]
        if not student_tokens:
            return False
        # If student provided multiple tokens, check if any token matches an accepted answer
        # or if the set is contained in the accepted set
        return any(token in norm_accepted for token in student_tokens)

    # String student answer
    norm_student = normalize_text(student_answer)
    if not norm_student:
        return False

    # Check word limit constraint if specified
    if max_words is not None and max_words > 0:
        if count_words(norm_student) > max_words:
            return False

    # Binary judgement normalization (True/False/Not Given)
    family_lower = (question_family or "").lower()
    type_lower = (block_type or "").lower()
    if "binary" in family_lower or "true_false" in type_lower or "yes_no" in type_lower:
        std_bin = normalize_binary_judgement(norm_student)
        norm_bin_accepted = [normalize_binary_judgement(a) for a in norm_accepted]
        return std_bin in norm_bin_accepted

    # Check direct match with accepted alternatives
    if norm_student in norm_accepted:
        return True

    # Punctuation/article stripping fallback (e.g., student wrote "the beach" and accepted is "beach")
    # For gap fill, sometimes articles are omitted in answers
    stripped_student = re.sub(r"^(a|an|the)\s+", "", norm_student).strip()
    if stripped_student in norm_accepted:
        return True

    return False


def calculate_band_score(
    raw_score: int,
    total_questions: int,
    section: SectionType,
    exam_module: str = "academic",
) -> float:
    """Calculate IELTS band score (0.0 to 9.0) using official band score conversion tables."""
    if total_questions <= 0 or raw_score <= 0:
        return 0.0

    # Scale raw score to 40 questions standard if test has fewer or more questions
    if total_questions == 40:
        effective_raw = raw_score
    else:
        effective_raw = round((raw_score / total_questions) * 40)

    effective_raw = min(40, max(0, effective_raw))

    if section == SectionType.READING:
        module_norm = (exam_module or "academic").strip().lower()
        if module_norm in {"academic", "ac"}:
            thresholds = ACADEMIC_READING_BAND_THRESHOLDS
        elif module_norm in {"general", "general_training", "gt"}:
            thresholds = GENERAL_TRAINING_READING_BAND_THRESHOLDS
        else:
            raise ValueError(
                f"Unsupported exam module '{exam_module}' for Reading. Must be 'academic' or 'general_training'."
            )
    else:
        thresholds = LISTENING_BAND_THRESHOLDS

    for min_raw, band in thresholds:
        if effective_raw >= min_raw:
            return band

    return 2.0 if effective_raw > 0 else 0.0


def is_multi_select_question(q: QuestionSnapshotItem) -> bool:
    """Check if a question belongs to a multiple_choice_multi block."""
    bt = (q.block_type or "").lower()
    qf = (q.question_family or "").lower()
    return "multi" in bt or "multi" in qf


def extract_choice_tokens(val: Any) -> list[str]:
    """Extract individual choice tokens from student answer."""
    if val is None:
        return []
    if isinstance(val, (list, set, tuple)):
        tokens: list[str] = []
        for item in val:
            tokens.extend(extract_choice_tokens(item))
        return tokens

    text = str(val).strip()
    if not text:
        return []

    # If comma, semicolon, or slash separated (e.g. "A, C" or "A; C" or "A / C")
    if re.search(r"[,;/]", text):
        parts = re.split(r"[,;/]+", text)
        return [normalize_text(p) for p in parts if normalize_text(p)]

    return [normalize_text(text)]


def _get_student_answer_for_question(
    q: QuestionSnapshotItem, student_answers: dict[str, Any]
) -> Any:
    """Retrieve student answer by question_id or question_number."""
    if q.question_id in student_answers:
        return student_answers[q.question_id]
    num_str = str(q.question_number)
    if num_str in student_answers:
        return student_answers[num_str]
    if q.question_number in student_answers:
        return student_answers[q.question_number]
    return ""


def evaluate_examination_attempt(
    questions: list[QuestionSnapshotItem],
    student_answers: dict[str, Any],
    section: SectionType,
    exam_module: str = "academic",
) -> ExaminationEvaluation:
    """Evaluate all questions in an examination snapshot against student submitted answers."""
    total_questions = len(questions)
    raw_score = 0
    results: list[QuestionResultItem] = []
    incorrect_question_numbers: list[int] = []

    # Group questions by block_id to properly score multi-select groups together
    # while preserving original order
    multi_groups: dict[str, list[tuple[int, QuestionSnapshotItem]]] = {}
    is_multi_by_index: dict[int, bool] = {}

    for idx, q in enumerate(questions):
        if is_multi_select_question(q):
            group_key = q.block_id or f"multi_group_{q.part_number}_{idx}"
            multi_groups.setdefault(group_key, []).append((idx, q))
            is_multi_by_index[idx] = True
        else:
            is_multi_by_index[idx] = False

    # Pre-evaluate multi-select groups with depleting pool of accepted answers
    multi_eval_by_index: dict[int, tuple[bool, Any]] = {}

    for group in multi_groups.values():
        # Pool of unique normalized accepted answers across this multi-select group
        accepted_pool: set[str] = set()
        for _, q in group:
            for ans in q.accepted_answers:
                if ans is not None:
                    accepted_pool.add(normalize_text(ans))

        remaining_accepted = set(accepted_pool)
        tokens_by_q_idx: dict[int, list[str]] = {}
        raw_ans_by_q_idx: dict[int, Any] = {}

        for orig_idx, q in group:
            raw_val = _get_student_answer_for_question(q, student_answers)
            raw_ans_by_q_idx[orig_idx] = raw_val
            tokens_by_q_idx[orig_idx] = extract_choice_tokens(raw_val)

        matched_token_by_idx: dict[int, str | None] = {orig_idx: None for orig_idx, _ in group}
        unmatched_tokens: list[str] = []

        # Pass 1: Direct question-to-first-token match
        for orig_idx, _ in group:
            tokens = tokens_by_q_idx[orig_idx]
            if tokens:
                first = tokens[0]
                if first in remaining_accepted:
                    matched_token_by_idx[orig_idx] = first
                    remaining_accepted.remove(first)
                    unmatched_tokens.extend(tokens[1:])
                else:
                    unmatched_tokens.extend(tokens)

        # Pass 2: Allocate extra submitted tokens to questions that didn't get a direct match
        for orig_idx, _ in group:
            if matched_token_by_idx[orig_idx] is None and unmatched_tokens:
                for token in list(unmatched_tokens):
                    if token in remaining_accepted:
                        matched_token_by_idx[orig_idx] = token
                        remaining_accepted.remove(token)
                        unmatched_tokens.remove(token)
                        break

        for orig_idx, _ in group:
            is_correct = matched_token_by_idx[orig_idx] is not None
            multi_eval_by_index[orig_idx] = (is_correct, raw_ans_by_q_idx[orig_idx])

    # Build final results in original question order
    for idx, q in enumerate(questions):
        if is_multi_by_index[idx]:
            correct, raw_ans = multi_eval_by_index[idx]
        else:
            raw_ans = _get_student_answer_for_question(q, student_answers)
            correct = is_answer_correct(
                student_answer=raw_ans,
                accepted_answers=q.accepted_answers,
                block_type=q.block_type,
                question_family=q.question_family,
                max_words=q.max_words,
            )

        if correct:
            raw_score += 1
        else:
            incorrect_question_numbers.append(q.question_number)

        results.append(
            QuestionResultItem(
                question_id=q.question_id,
                question_number=q.question_number,
                student_answer=raw_ans if raw_ans is not None else "",
                accepted_answers=q.accepted_answers,
                is_correct=correct,
            )
        )

    percentage = round((raw_score / total_questions * 100), 2) if total_questions > 0 else 0.0
    band_score = calculate_band_score(raw_score, total_questions, section, exam_module)
    incorrect_count = total_questions - raw_score

    return ExaminationEvaluation(
        raw_score=raw_score,
        total_questions=total_questions,
        percentage=percentage,
        band_score=band_score,
        incorrect_count=incorrect_count,
        incorrect_question_numbers=incorrect_question_numbers,
        results=results,
    )
