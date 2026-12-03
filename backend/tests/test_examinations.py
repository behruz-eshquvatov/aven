import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient

from app.core.security import create_access_token
from app.infrastructure.database import db_manager
from app.modules.examinations.domain.entities import (
    AttemptStatus,
    ExaminationAttempt,
    SectionType,
)
from app.modules.examinations.domain.scoring import (
    calculate_band_score,
    count_words,
    is_answer_correct,
    normalize_text,
)

# ==============================================================================
# 1. PURE DOMAIN & SCORING UNIT TESTS
# ==============================================================================


def test_text_normalization_and_word_counts():
    assert normalize_text("  Ardleigh  ") == "ardleigh"
    assert normalize_text("NEWSPAPER\n\t") == "newspaper"
    assert normalize_text("  two   separate   words ") == "two separate words"
    assert count_words("one") == 1
    assert count_words("  two  words ") == 2
    assert count_words("") == 0


def test_gap_fill_scoring_with_word_limits_and_variants():
    # Accepted alternatives
    accepted = ["beach", "beaches"]
    assert is_answer_correct("beach", accepted, max_words=1) is True
    assert is_answer_correct("BEACHES", accepted, max_words=1) is True
    assert is_answer_correct("mountain", accepted, max_words=1) is False

    # Strict word limit constraint
    assert is_answer_correct("on the beach", accepted, max_words=1) is False  # 3 words > 1

    # Multi-word answer with max_words = 2
    accepted_mw = ["photo card", "photo cards"]
    assert is_answer_correct("Photo Card", accepted_mw, max_words=2) is True
    assert is_answer_correct("a new photo card", accepted_mw, max_words=2) is False  # 4 words > 2


def test_binary_judgement_normalization():
    accepted_true = ["TRUE"]
    assert is_answer_correct("True", accepted_true, question_family="binary_judgement") is True
    assert is_answer_correct("t", accepted_true, question_family="binary_judgement") is True
    assert is_answer_correct("false", accepted_true, question_family="binary_judgement") is False

    accepted_ng = ["NOT GIVEN"]
    assert is_answer_correct("NG", accepted_ng, question_family="binary_judgement") is True
    assert is_answer_correct("not given", accepted_ng, question_family="binary_judgement") is True


def test_ielts_band_score_tables():
    # Listening table (40 questions)
    assert calculate_band_score(40, 40, SectionType.LISTENING) == 9.0
    assert calculate_band_score(39, 40, SectionType.LISTENING) == 9.0
    assert calculate_band_score(38, 40, SectionType.LISTENING) == 8.5
    assert calculate_band_score(37, 40, SectionType.LISTENING) == 8.5
    assert calculate_band_score(35, 40, SectionType.LISTENING) == 8.0
    assert calculate_band_score(32, 40, SectionType.LISTENING) == 7.5
    assert calculate_band_score(30, 40, SectionType.LISTENING) == 7.0
    assert calculate_band_score(26, 40, SectionType.LISTENING) == 6.5
    assert calculate_band_score(23, 40, SectionType.LISTENING) == 6.0
    assert calculate_band_score(18, 40, SectionType.LISTENING) == 5.5
    assert calculate_band_score(16, 40, SectionType.LISTENING) == 5.0
    assert calculate_band_score(13, 40, SectionType.LISTENING) == 4.5
    assert calculate_band_score(11, 40, SectionType.LISTENING) == 4.0
    assert calculate_band_score(8, 40, SectionType.LISTENING) == 3.5
    assert calculate_band_score(6, 40, SectionType.LISTENING) == 3.0
    assert calculate_band_score(4, 40, SectionType.LISTENING) == 2.5
    assert calculate_band_score(0, 40, SectionType.LISTENING) == 0.0

    # Academic Reading table (40 questions)
    assert calculate_band_score(40, 40, SectionType.READING, exam_module="academic") == 9.0
    assert calculate_band_score(39, 40, SectionType.READING, exam_module="academic") == 9.0
    assert calculate_band_score(38, 40, SectionType.READING, exam_module="academic") == 8.5
    assert calculate_band_score(37, 40, SectionType.READING, exam_module="academic") == 8.5
    assert calculate_band_score(35, 40, SectionType.READING, exam_module="academic") == 8.0
    assert calculate_band_score(33, 40, SectionType.READING, exam_module="academic") == 7.5
    assert calculate_band_score(30, 40, SectionType.READING, exam_module="academic") == 7.0
    assert calculate_band_score(27, 40, SectionType.READING, exam_module="academic") == 6.5
    assert calculate_band_score(23, 40, SectionType.READING, exam_module="academic") == 6.0
    assert calculate_band_score(19, 40, SectionType.READING, exam_module="academic") == 5.5
    assert calculate_band_score(15, 40, SectionType.READING, exam_module="academic") == 5.0
    assert calculate_band_score(13, 40, SectionType.READING, exam_module="academic") == 4.5
    assert calculate_band_score(10, 40, SectionType.READING, exam_module="academic") == 4.0
    assert calculate_band_score(8, 40, SectionType.READING, exam_module="academic") == 3.5
    assert calculate_band_score(6, 40, SectionType.READING, exam_module="academic") == 3.0
    assert calculate_band_score(4, 40, SectionType.READING, exam_module="academic") == 2.5
    assert calculate_band_score(0, 40, SectionType.READING, exam_module="academic") == 0.0

    # General Training Reading table (40 questions)
    assert calculate_band_score(40, 40, SectionType.READING, exam_module="general_training") == 9.0
    assert calculate_band_score(39, 40, SectionType.READING, exam_module="general_training") == 8.5
    assert calculate_band_score(37, 40, SectionType.READING, exam_module="general_training") == 8.0
    assert calculate_band_score(36, 40, SectionType.READING, exam_module="general_training") == 7.5
    assert calculate_band_score(34, 40, SectionType.READING, exam_module="general_training") == 7.0
    assert calculate_band_score(32, 40, SectionType.READING, exam_module="general_training") == 6.5
    assert calculate_band_score(30, 40, SectionType.READING, exam_module="general_training") == 6.0
    assert calculate_band_score(27, 40, SectionType.READING, exam_module="general_training") == 5.5
    assert calculate_band_score(23, 40, SectionType.READING, exam_module="general_training") == 5.0
    assert calculate_band_score(19, 40, SectionType.READING, exam_module="general_training") == 4.5
    assert calculate_band_score(15, 40, SectionType.READING, exam_module="general_training") == 4.0
    assert calculate_band_score(12, 40, SectionType.READING, exam_module="general_training") == 3.5
    assert calculate_band_score(9, 40, SectionType.READING, exam_module="general_training") == 3.0
    assert calculate_band_score(6, 40, SectionType.READING, exam_module="general_training") == 2.5
    assert calculate_band_score(4, 40, SectionType.READING, exam_module="general_training") == 2.0
    assert calculate_band_score(0, 40, SectionType.READING, exam_module="general_training") == 0.0

    # Verify that GT and Academic differ appropriately for same raw score
    # e.g., 30 raw is Band 7.0 in Academic, but Band 6.0 in General Training
    assert calculate_band_score(30, 40, SectionType.READING, exam_module="academic") == 7.0
    assert calculate_band_score(30, 40, SectionType.READING, exam_module="general_training") == 6.0

    # Invalid module raises ValueError
    with pytest.raises(ValueError, match="Unsupported exam module"):
        calculate_band_score(30, 40, SectionType.READING, exam_module="invalid_module")

    # Scaled practice test (e.g. 10 questions)
    assert calculate_band_score(10, 10, SectionType.LISTENING) == 9.0
    assert calculate_band_score(5, 10, SectionType.LISTENING) == 5.5


def test_multi_select_scoring_regression():
    from app.modules.examinations.domain.entities import QuestionSnapshotItem
    from app.modules.examinations.domain.scoring import evaluate_examination_attempt

    # Multi-select 2-choice block (Questions 11 & 12, accepted: A, C)
    q11 = QuestionSnapshotItem(
        question_id="q11",
        question_number=11,
        block_id="block_multi_2",
        part_number=2,
        block_type="multiple_choice_multi",
        question_family="multiple_choice",
        instruction="Choose TWO letters, A-E.",
        max_words=None,
        display_title="Block 2 Multi",
        options=[{"key": "A"}, {"key": "B"}, {"key": "C"}, {"key": "D"}, {"key": "E"}],
        accepted_answers=["A", "C"],
    )
    q12 = QuestionSnapshotItem(
        question_id="q12",
        question_number=12,
        block_id="block_multi_2",
        part_number=2,
        block_type="multiple_choice_multi",
        question_family="multiple_choice",
        instruction="Choose TWO letters, A-E.",
        max_words=None,
        display_title="Block 2 Multi",
        options=[{"key": "A"}, {"key": "B"}, {"key": "C"}, {"key": "D"}, {"key": "E"}],
        accepted_answers=["A", "C"],
    )

    questions_2 = [q11, q12]

    # 1. All correct distinct answers (A and C) -> 2 points
    eval_all_correct = evaluate_examination_attempt(
        questions=questions_2,
        student_answers={"q11": "A", "q12": "C"},
        section=SectionType.LISTENING,
    )
    assert eval_all_correct.raw_score == 2
    assert eval_all_correct.results[0].is_correct is True
    assert eval_all_correct.results[1].is_correct is True

    # 2. Repeated correct answer (A and A) -> MUST BE 1 POINT, NOT 2!
    eval_repeated = evaluate_examination_attempt(
        questions=questions_2,
        student_answers={"q11": "A", "q12": "A"},
        section=SectionType.LISTENING,
    )
    assert eval_repeated.raw_score == 1
    assert eval_repeated.results[0].is_correct is True
    assert eval_repeated.results[1].is_correct is False
    assert 12 in eval_repeated.incorrect_question_numbers

    # 3. One correct and one incorrect answer (A and B) -> 1 point
    eval_one_inc = evaluate_examination_attempt(
        questions=questions_2,
        student_answers={"q11": "A", "q12": "B"},
        section=SectionType.LISTENING,
    )
    assert eval_one_inc.raw_score == 1
    assert eval_one_inc.results[0].is_correct is True
    assert eval_one_inc.results[1].is_correct is False

    # 4. Missing answer (A and empty) -> 1 point
    eval_missing = evaluate_examination_attempt(
        questions=questions_2,
        student_answers={"q11": "A", "q12": ""},
        section=SectionType.LISTENING,
    )
    assert eval_missing.raw_score == 1
    assert eval_missing.results[0].is_correct is True
    assert eval_missing.results[1].is_correct is False

    # 5. Combined / extra answers submitted into first input (q11: "A, C", q12: "") -> 2 points
    eval_combined = evaluate_examination_attempt(
        questions=questions_2,
        student_answers={"q11": ["A", "C"], "q12": ""},
        section=SectionType.LISTENING,
    )
    assert eval_combined.raw_score == 2
    assert eval_combined.results[0].is_correct is True
    assert eval_combined.results[1].is_correct is True

    # 6. Submitted in different order (C in q11, A in q12) -> 2 points
    eval_reversed = evaluate_examination_attempt(
        questions=questions_2,
        student_answers={"q11": "C", "q12": "A"},
        section=SectionType.LISTENING,
    )
    assert eval_reversed.raw_score == 2
    assert eval_reversed.results[0].is_correct is True
    assert eval_reversed.results[1].is_correct is True

    # 7. Case and whitespace normalization ("  c  ", "\ta\n") -> 2 points
    eval_norm = evaluate_examination_attempt(
        questions=questions_2,
        student_answers={"q11": "  c  ", "q12": "\ta\n"},
        section=SectionType.LISTENING,
    )
    assert eval_norm.raw_score == 2
    assert eval_norm.results[0].is_correct is True
    assert eval_norm.results[1].is_correct is True

    # 8. Questions with MORE THAN TWO required selections (3 selections: B, D, F)
    q21 = QuestionSnapshotItem(
        question_id="q21",
        question_number=21,
        block_id="block_multi_3",
        part_number=3,
        block_type="multiple_choice_multi",
        question_family="multiple_choice",
        instruction="Choose THREE letters, A-G.",
        max_words=None,
        display_title="Block 3 Multi",
        options=[],
        accepted_answers=["B", "D", "F"],
    )
    q22 = QuestionSnapshotItem(
        question_id="q22",
        question_number=22,
        block_id="block_multi_3",
        part_number=3,
        block_type="multiple_choice_multi",
        question_family="multiple_choice",
        instruction="Choose THREE letters, A-G.",
        max_words=None,
        display_title="Block 3 Multi",
        options=[],
        accepted_answers=["B", "D", "F"],
    )
    q23 = QuestionSnapshotItem(
        question_id="q23",
        question_number=23,
        block_id="block_multi_3",
        part_number=3,
        block_type="multiple_choice_multi",
        question_family="multiple_choice",
        instruction="Choose THREE letters, A-G.",
        max_words=None,
        display_title="Block 3 Multi",
        options=[],
        accepted_answers=["B", "D", "F"],
    )

    questions_3 = [q21, q22, q23]

    # 3 distinct correct -> 3 points
    res_3_correct = evaluate_examination_attempt(
        questions=questions_3,
        student_answers={"q21": "B", "q22": "D", "q23": "F"},
        section=SectionType.LISTENING,
    )
    assert res_3_correct.raw_score == 3

    # All 3 same answer (B, B, B) -> 1 point
    res_3_repeats = evaluate_examination_attempt(
        questions=questions_3,
        student_answers={"q21": "B", "q22": "B", "q23": "B"},
        section=SectionType.LISTENING,
    )
    assert res_3_repeats.raw_score == 1

    # 2 same + 1 distinct (B, B, D) -> 2 points
    res_2_repeats = evaluate_examination_attempt(
        questions=questions_3,
        student_answers={"q21": "B", "q22": "B", "q23": "D"},
        section=SectionType.LISTENING,
    )
    assert res_2_repeats.raw_score == 2

    # Different order (F, B, D) -> 3 points
    res_3_diff_order = evaluate_examination_attempt(
        questions=questions_3,
        student_answers={"q21": "F", "q22": "B", "q23": "D"},
        section=SectionType.LISTENING,
    )
    assert res_3_diff_order.raw_score == 3


def test_domain_attempt_lifecycle_methods():
    now = datetime.now(UTC)
    expires = now + timedelta(seconds=1800)
    attempt = ExaminationAttempt(
        id="att_test_1",
        student_id="stu_1",
        organization_id=None,
        assignment_id=None,
        test_id="lc_cmbr_10_1",
        test_title="Cambridge 10 Test 1",
        section=SectionType.LISTENING,
        status=AttemptStatus.IN_PROGRESS,
        attempt_number=1,
        duration_seconds=1800,
        grace_period_seconds=15,
        started_at=now,
        expires_at=expires,
        submitted_at=None,
        submit_reason=None,
        question_snapshot=[],
    )

    assert attempt.is_active() is True
    assert attempt.is_expired(now) is False
    assert attempt.calculate_remaining_seconds(now) == 1800
    assert attempt.can_modify_answers(now) is True

    # Test expired time
    late_time = expires + timedelta(seconds=30)
    assert attempt.is_expired(late_time) is True
    assert attempt.can_modify_answers(late_time) is False


# ==============================================================================
# 2. API INTEGRATION TESTS (ATTEMPT LIFECYCLE, SECURITY, SCORING)
# ==============================================================================


@pytest.fixture(autouse=True)
async def seed_lc_cmbr_10_1(async_client: AsyncClient):
    """Ensure lc_cmbr_10_1 exists in listening_tests and listening_blocks for tests."""
    from app.infrastructure.database import db_manager

    db = db_manager.get_database()
    existing = await db["listening_tests"].find_one({"_id": "lc_cmbr_10_1"})
    if existing:
        yield
        return

    block_id = "lc_cmbr_10_1_block_1"
    questions = [
        {"id": "q1", "number": 1, "answer": ["Ardleigh"]},
        {"id": "q2", "number": 2, "answer": ["newspaper"]},
        {"id": "q3", "number": 3, "answer": ["theme"]},
        {"id": "q4", "number": 4, "answer": ["tent"]},
        {"id": "q5", "number": 5, "answer": ["castle"]},
        {"id": "q6", "number": 6, "answer": ["beach", "beaches"]},
        {"id": "q7", "number": 7, "answer": ["2020"]},
        {"id": "q8", "number": 8, "answer": ["flight"]},
        {"id": "q9", "number": 9, "answer": ["429"]},
        {"id": "q10", "number": 10, "answer": ["dinner"]},
        {"id": "q11", "number": 11, "answer": ["A", "C"]},
        {"id": "q12", "number": 12, "answer": ["A", "C"]},
        {"id": "q13", "number": 13, "answer": ["health problems"]},
        {"id": "q14", "number": 14, "answer": ["safety rules"]},
        {"id": "q15", "number": 15, "answer": ["plan"]},
        {"id": "q16", "number": 16, "answer": ["joining"]},
        {"id": "q17", "number": 17, "answer": ["free entry"]},
        {"id": "q18", "number": 18, "answer": ["peak"]},
        {"id": "q19", "number": 19, "answer": ["guests"]},
        {"id": "q20", "number": 20, "answer": ["photo card", "photo cards"]},
        {"id": "q21", "number": 21, "answer": ["C"]},
        {"id": "q22", "number": 22, "answer": ["A"]},
        {"id": "q23", "number": 23, "answer": ["B"]},
    ]
    for q_num in range(24, 41):
        questions.append(
            {
                "id": f"q{q_num}",
                "number": q_num,
                "answer": [f"ans{q_num}"],
            }
        )

    await db["listening_blocks"].insert_one(
        {
            "_id": block_id,
            "testId": "lc_cmbr_10_1",
            "partNumber": 1,
            "questionRange": {"start": 1, "end": 40},
            "questions": questions,
        }
    )
    await db["listening_tests"].insert_one(
        {
            "_id": "lc_cmbr_10_1",
            "title": "Cambridge 10 Test 1",
            "status": "published",
            "module": "academic",
            "parts": [
                {
                    "partNumber": 1,
                    "questionRange": {"start": 1, "end": 40},
                    "blocks": [{"blockId": block_id, "order": 1}],
                }
            ],
        }
    )

    try:
        yield
    finally:
        await db["listening_tests"].delete_one({"_id": "lc_cmbr_10_1"})
        await db["listening_blocks"].delete_one({"_id": block_id})


@pytest.mark.asyncio
async def test_start_attempt_snapshots_content_and_strips_answer_keys(
    async_client: AsyncClient,
):
    """Verify that starting an attempt creates a server-authoritative session with question snapshot

    and strictly hides correct answer keys from the student.
    """
    suffix = uuid.uuid4().hex[:6]
    student_id = f"usr_stu_{suffix}"
    student_email = f"student_{suffix}@test.com"
    token = create_access_token(student_id, student_email, "student")
    headers = {"Authorization": f"Bearer {token}"}

    payload = {
        "testId": "lc_cmbr_10_1",
        "section": "listening",
        "durationSeconds": 1800,
    }

    res = await async_client.post(
        "/api/v1/examinations/attempts/start",
        json=payload,
        headers=headers,
    )
    assert res.status_code == 201
    data = res.json()["attempt"]

    assert data["testId"] == "lc_cmbr_10_1"
    assert data["studentId"] == student_id
    assert data["status"] == "in_progress"
    assert data["durationSeconds"] == 1800
    assert data["remainingSeconds"] > 0
    assert "startedAt" in data
    assert "expiresAt" in data

    # Verify questions are present in snapshot
    questions = data["questions"]
    assert len(questions) == 40

    # CRITICAL SECURITY CHECK: Ensure zero answer keys exist in student-facing question snapshot!
    for q in questions:
        assert "acceptedAnswers" not in q
        assert "accepted_answers" not in q
        assert "answer" not in q
        assert "correctAnswer" not in q


@pytest.mark.asyncio
async def test_session_recovery_and_timer_preservation(async_client: AsyncClient):
    """Verify that reopening an active exam session returns the existing session

    and calculates the exact remaining server time without resetting the timer.
    """
    suffix = uuid.uuid4().hex[:6]
    student_id = f"usr_stu_{suffix}"
    student_email = f"student_{suffix}@test.com"
    token = create_access_token(student_id, student_email, "student")
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Start attempt
    res1 = await async_client.post(
        "/api/v1/examinations/attempts/start",
        json={"testId": "lc_cmbr_10_1", "section": "listening"},
        headers=headers,
    )
    assert res1.status_code == 201
    attempt1 = res1.json()["attempt"]
    attempt_id = attempt1["id"]
    started_at = attempt1["startedAt"]

    # 2. Query active attempt endpoint
    res_active = await async_client.get(
        "/api/v1/examinations/attempts/active?testId=lc_cmbr_10_1",
        headers=headers,
    )
    assert res_active.status_code == 200
    active_data = res_active.json()["attempt"]
    assert active_data["id"] == attempt_id
    assert active_data["startedAt"] == started_at
    assert active_data["remainingSeconds"] <= 1800

    # 3. Call start again (simulate page refresh or double click)
    res2 = await async_client.post(
        "/api/v1/examinations/attempts/start",
        json={"testId": "lc_cmbr_10_1", "section": "listening"},
        headers=headers,
    )
    assert res2.status_code == 201
    attempt2 = res2.json()["attempt"]
    # Must return the SAME in-progress attempt, not create a new one!
    assert attempt2["id"] == attempt_id
    assert attempt2["startedAt"] == started_at


@pytest.mark.asyncio
async def test_atomic_answer_persistence_and_validation(async_client: AsyncClient):
    """Verify that student answer updates are persisted atomically during an active attempt,

    and invalid question IDs are rejected.
    """
    suffix = uuid.uuid4().hex[:6]
    student_id = f"usr_stu_{suffix}"
    student_email = f"student_{suffix}@test.com"
    token = create_access_token(student_id, student_email, "student")
    headers = {"Authorization": f"Bearer {token}"}

    # Start attempt
    start_res = await async_client.post(
        "/api/v1/examinations/attempts/start",
        json={"testId": "lc_cmbr_10_1", "section": "listening"},
        headers=headers,
    )
    attempt_id = start_res.json()["attempt"]["id"]

    # Save answers
    save_payload = {
        "answers": {
            "q1": "Ardleigh",
            "q2": "newspaper",
            "q3": "theme",
        }
    }
    save_res = await async_client.put(
        f"/api/v1/examinations/attempts/{attempt_id}/answers",
        json=save_payload,
        headers=headers,
    )
    assert save_res.status_code == 200
    save_data = save_res.json()
    assert save_data["saved"] is True
    assert save_data["attemptId"] == attempt_id

    # Verify attempt reflects saved answers
    get_res = await async_client.get(
        f"/api/v1/examinations/attempts/{attempt_id}",
        headers=headers,
    )
    assert get_res.status_code == 200
    saved_answers = get_res.json()["attempt"]["savedAnswers"]
    assert saved_answers["q1"] == "Ardleigh"
    assert saved_answers["q2"] == "newspaper"
    assert saved_answers["q3"] == "theme"

    # Reject invalid question ID
    invalid_save = {
        "answers": {
            "q9999": "malicious input",
        }
    }
    invalid_res = await async_client.put(
        f"/api/v1/examinations/attempts/{attempt_id}/answers",
        json=invalid_save,
        headers=headers,
    )
    assert invalid_res.status_code == 400


@pytest.mark.asyncio
async def test_authoritative_backend_scoring_and_band_conversion(
    async_client: AsyncClient,
):
    """Verify that the backend objectively evaluates examination answers,

    applies official IELTS band scales, and returns detailed question breakdowns.
    """
    suffix = uuid.uuid4().hex[:6]
    student_id = f"usr_stu_{suffix}"
    student_email = f"student_{suffix}@test.com"
    token = create_access_token(student_id, student_email, "student")
    headers = {"Authorization": f"Bearer {token}"}

    # Start attempt
    start_res = await async_client.post(
        "/api/v1/examinations/attempts/start",
        json={"testId": "lc_cmbr_10_1", "section": "listening"},
        headers=headers,
    )
    attempt_id = start_res.json()["attempt"]["id"]

    # In Cambridge 10 Test 1 Listening:
    # Q1: ['Ardleigh'], Q2: ['newspaper'], Q3: ['theme'], Q4: ['tent'], Q5: ['castle'], Q6: ['beach', 'beaches']
    # Q7: ['2020'], Q8: ['flight'], Q9: ['429'], Q10: ['dinner']
    # Q11: ['A', 'C'], Q12: ['A', 'C']
    # Q13: ['health problems'], Q14: ['safety rules'], Q15: ['plan'], Q16: ['joining']
    # Q17: ['free entry'], Q18: ['peak'], Q19: ['guests'], Q20: ['photo card', 'photo cards']
    # Q21: ['C'], Q22: ['A'], Q23: ['B']
    # Provide 23 correct answers -> should produce Band 6.0 (23-25 is Band 6.0)!
    answers = {
        "q1": "ardleigh",  # lower case test
        "q2": " NEWSPAPER ",  # upper case with whitespace
        "q3": "theme",
        "q4": "tent",
        "q5": "castle",
        "q6": "beaches",  # alternative plural form test
        "q7": "2020",
        "q8": "flight",
        "q9": "429",
        "q10": "dinner",
        "q11": "A",
        "q12": "C",
        "q13": "health problems",
        "q14": "safety rules",
        "q15": "plan",
        "q16": "joining",
        "q17": "free entry",
        "q18": "peak",
        "q19": "guests",
        "q20": "photo card",
        "q21": "C",
        "q22": "A",
        "q23": "B",
        # Intentionally wrong answers for the rest:
        "q24": "WRONG_ANSWER",
        "q25": "WRONG_ANSWER",
    }

    # Submit attempt
    submit_res = await async_client.post(
        f"/api/v1/examinations/attempts/{attempt_id}/submit",
        json={"submitReason": "manual", "answers": answers},
        headers=headers,
    )
    assert submit_res.status_code == 200
    data = submit_res.json()

    assert data["attempt"]["status"] == "submitted"
    eval_data = data["evaluation"]
    assert eval_data["rawScore"] == 23
    assert eval_data["totalQuestions"] == 40
    assert eval_data["bandScore"] == 6.0  # 23-25 is Band 6.0
    assert eval_data["incorrectCount"] == 17

    # Post-submission, student can view results with accepted answers
    res_details = await async_client.get(
        f"/api/v1/examinations/attempts/{attempt_id}/result",
        headers=headers,
    )
    assert res_details.status_code == 200
    res_data = res_details.json()
    assert res_data["evaluation"]["rawScore"] == 23

    # Check question-level review
    q1_result = next(r for r in res_data["evaluation"]["results"] if r["questionId"] == "q1")
    assert q1_result["isCorrect"] is True
    assert "Ardleigh" in q1_result["acceptedAnswers"]

    q24_result = next(r for r in res_data["evaluation"]["results"] if r["questionId"] == "q24")
    assert q24_result["isCorrect"] is False


@pytest.mark.asyncio
async def test_submission_idempotency_and_post_submission_immutability(
    async_client: AsyncClient,
):
    """Verify that multiple duplicate submissions return identical results idempotently,

    and answers cannot be modified once submitted.
    """
    suffix = uuid.uuid4().hex[:6]
    student_id = f"usr_stu_{suffix}"
    student_email = f"student_{suffix}@test.com"
    token = create_access_token(student_id, student_email, "student")
    headers = {"Authorization": f"Bearer {token}"}

    # Start attempt
    start_res = await async_client.post(
        "/api/v1/examinations/attempts/start",
        json={"testId": "lc_cmbr_10_1", "section": "listening"},
        headers=headers,
    )
    attempt_id = start_res.json()["attempt"]["id"]

    submit_payload = {
        "submitReason": "manual",
        "answers": {"q1": "Ardleigh", "q2": "newspaper"},
    }

    # First submit
    res1 = await async_client.post(
        f"/api/v1/examinations/attempts/{attempt_id}/submit",
        json=submit_payload,
        headers=headers,
    )
    assert res1.status_code == 200
    result1 = res1.json()
    first_score = result1["evaluation"]["rawScore"]
    first_submitted_at = result1["attempt"]["submittedAt"]

    # Duplicate second submit (simulate retry or double click)
    res2 = await async_client.post(
        f"/api/v1/examinations/attempts/{attempt_id}/submit",
        json=submit_payload,
        headers=headers,
    )
    assert res2.status_code == 200
    result2 = res2.json()

    # IDEMPOTENCY: Exact same outcome without corrupting state or resetting timestamp
    assert result2["evaluation"]["rawScore"] == first_score
    assert datetime.fromisoformat(result2["attempt"]["submittedAt"]) == datetime.fromisoformat(
        first_submitted_at
    )

    # POST-SUBMISSION IMMUTABILITY: Modifying answers after submission must be rejected
    res_tamper = await async_client.put(
        f"/api/v1/examinations/attempts/{attempt_id}/answers",
        json={"answers": {"q3": "theme"}},
        headers=headers,
    )
    assert res_tamper.status_code == 409


@pytest.mark.asyncio
async def test_cross_student_authorization_protection(async_client: AsyncClient):
    """Verify that Student B cannot view, modify, or submit Student A's exam attempt."""
    suffix_a = uuid.uuid4().hex[:6]
    student_a_id = f"usr_stu_a_{suffix_a}"
    token_a = create_access_token(student_a_id, f"a_{suffix_a}@test.com", "student")
    headers_a = {"Authorization": f"Bearer {token_a}"}

    suffix_b = uuid.uuid4().hex[:6]
    student_b_id = f"usr_stu_b_{suffix_b}"
    token_b = create_access_token(student_b_id, f"b_{suffix_b}@test.com", "student")
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # Student A starts attempt
    start_res = await async_client.post(
        "/api/v1/examinations/attempts/start",
        json={"testId": "lc_cmbr_10_1", "section": "listening"},
        headers=headers_a,
    )
    attempt_id = start_res.json()["attempt"]["id"]

    # Student B tries to access Student A's attempt
    res_read = await async_client.get(
        f"/api/v1/examinations/attempts/{attempt_id}",
        headers=headers_b,
    )
    assert res_read.status_code == 403

    # Student B tries to save answers on Student A's attempt
    res_save = await async_client.put(
        f"/api/v1/examinations/attempts/{attempt_id}/answers",
        json={"answers": {"q1": "hacked"}},
        headers=headers_b,
    )
    assert res_save.status_code == 403

    # Student B tries to submit Student A's attempt
    res_submit = await async_client.post(
        f"/api/v1/examinations/attempts/{attempt_id}/submit",
        json={"submitReason": "malicious"},
        headers=headers_b,
    )
    assert res_submit.status_code == 403


@pytest.mark.asyncio
async def test_legacy_listening_submit_endpoint_compatibility(
    async_client: AsyncClient,
):
    """Verify backward compatibility with legacy Express POST /api/v1/listening-tests/{testId}/submit."""
    suffix = uuid.uuid4().hex[:6]
    student_id = f"usr_stu_{suffix}"
    student_email = f"student_{suffix}@test.com"
    token = create_access_token(student_id, student_email, "student")
    headers = {"Authorization": f"Bearer {token}"}

    legacy_payload = {
        "submitReason": "manual",
        "timeSpentSeconds": 1200,
        "answers": {
            "q1": "Ardleigh",
            "q2": "newspaper",
            "q3": "theme",
            "q4": "tent",
        },
        # Legacy frontend attempted to send its own evaluation; backend must evaluate objectively!
        "evaluation": {
            "correctCount": 999,  # Bogus client count
            "totalQuestions": 40,
        },
    }

    res = await async_client.post(
        "/api/v1/listening-tests/lc_cmbr_10_1/submit",
        json=legacy_payload,
        headers=headers,
    )
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    # Server computed real raw score (4 correct), not the bogus 999!
    assert data["evaluation"]["rawScore"] == 4
    assert data["evaluation"]["totalQuestions"] == 40


async def test_listening_full_completion_unlocks_next_practice_test(async_client: AsyncClient):
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex
    student_id = f"student-{suffix}"
    token = create_access_token(student_id, f"{student_id}@test.com", "student")
    headers = {"Authorization": f"Bearer {token}"}
    catalog = "/api/v1/listening-tests"
    source = await db["listening_tests"].find_one({"_id": "lc_cmbr_10_1"})
    first, second = f"00-first-{suffix}", f"01-second-{suffix}"
    await db["listening_tests"].insert_many(
        [{**source, "_id": test_id, "createdAt": None} for test_id in (first, second)]
    )
    payload = {
        "attemptCategory": "additional",
        "sourceType": "listening_full",
        "answers": {"q1": "Ardleigh"},
    }
    try:
        locked = await async_client.post(
            f"{catalog}/{second}/submit", json=payload, headers=headers
        )
        assert locked.status_code == 403, locked.text
        completed = await async_client.post(
            f"{catalog}/{first}/submit", json=payload, headers=headers
        )
        assert completed.status_code == 200, completed.text
        next_test = await async_client.get(f"{catalog}/{second}", headers=headers)
        assert next_test.json()["test"]["progressStatus"] == "locked"

        block_id = source["parts"][0]["blocks"][0]["blockId"]
        block = await db["listening_blocks"].find_one({"_id": block_id})
        passing_answers = {question["id"]: question["answer"][0] for question in block["questions"]}
        passed = await async_client.post(
            f"{catalog}/{first}/submit",
            json={**payload, "answers": passing_answers},
            headers=headers,
        )
        assert passed.status_code == 200, passed.text
        assert passed.json()["evaluation"]["band"] >= 6.5
        next_test = await async_client.get(f"{catalog}/{second}", headers=headers)
        assert next_test.json()["test"]["progressStatus"] == "available"
    finally:
        await db["listening_tests"].delete_many({"_id": {"$in": [first, second]}})


@pytest.mark.asyncio
async def test_study_activity_tracked_on_exam_submission(async_client: AsyncClient):
    """Verify that completing an examination attempt automatically creates a study activity event."""
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:6]
    student_id = f"usr_stu_{suffix}"
    student_email = f"student_{suffix}@test.com"
    token = create_access_token(student_id, student_email, "student")
    headers = {"Authorization": f"Bearer {token}"}

    # Start and submit attempt
    start_res = await async_client.post(
        "/api/v1/examinations/attempts/start",
        json={"testId": "lc_cmbr_10_1", "section": "listening"},
        headers=headers,
    )
    attempt_id = start_res.json()["attempt"]["id"]

    await async_client.post(
        f"/api/v1/examinations/attempts/{attempt_id}/submit",
        json={"submitReason": "manual", "answers": {"q1": "Ardleigh"}},
        headers=headers,
    )

    # Check study_activities collection
    activity_doc = await db["study_activities"].find_one(
        {
            "studentId": student_id,
            "sourceResourceId": attempt_id,
        }
    )
    assert activity_doc is not None
    assert activity_doc["eventType"] == "listening_practice_completed"
    assert activity_doc["metadata"]["raw_score"] == 1


# ==============================================================================
# PHASE 5.2 HARDENING INTEGRATION TESTS
# ==============================================================================


@pytest.mark.asyncio
async def test_reading_multi_collection_hydration_and_lifecycle(async_client: AsyncClient):
    """Verify that Reading examinations properly hydrate from reading_tests ->

    reading_passages -> reading_blocks multi-collection architecture, order correctly,
    sanitize answer keys, and evaluate using Academic Reading band scale.
    """
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:6]
    test_id = f"rc_test_fixture_{suffix}"
    p1_id = f"rc_pass_{suffix}_1"
    p2_id = f"rc_pass_{suffix}_2"
    p3_id = f"rc_pass_{suffix}_3"
    b1_id = f"rc_blk_{suffix}_1"
    b2_id = f"rc_blk_{suffix}_2"
    b3_id = f"rc_blk_{suffix}_3"
    b4_id = f"rc_blk_{suffix}_4"

    try:
        # 1. Seed reading_passages
        await db["reading_passages"].insert_many(
            [
                {
                    "_id": p1_id,
                    "title": "Passage 1: Architecture of Ancient Wells",
                    "passageNumber": 1,
                    "status": "published",
                },
                {
                    "_id": p2_id,
                    "title": "Passage 2: The Migration of Butterflies",
                    "passageNumber": 2,
                    "status": "published",
                },
                {
                    "_id": p3_id,
                    "title": "Passage 3: Neurobiology of Memory",
                    "passageNumber": 3,
                    "status": "published",
                },
            ]
        )

        # 2. Seed reading_blocks across 3 passages (Total 40 questions)
        # Block 1 (Passage 1): Q1-Q6 Matching Headings
        q_b1 = [{"id": f"rq{i}", "number": i, "answers": [f"heading_{i}"]} for i in range(1, 7)]
        # Block 2 (Passage 1): Q7-Q13 True/False/Not Given
        q_b2 = [
            {"id": f"rq{i}", "number": i, "answers": ["TRUE" if i % 2 == 0 else "FALSE"]}
            for i in range(7, 14)
        ]
        # Block 3 (Passage 2): Q14-Q26 Summary Completion
        q_b3 = [{"id": f"rq{i}", "number": i, "answers": [f"answer_{i}"]} for i in range(14, 27)]
        # Block 4 (Passage 3): Q27-Q40 Multiple Choice & Sentence Completion
        q_b4 = [{"id": f"rq{i}", "number": i, "answers": [f"opt_{i}"]} for i in range(27, 41)]

        await db["reading_blocks"].insert_many(
            [
                {
                    "_id": b1_id,
                    "passageId": p1_id,
                    "blockType": "matching_headings",
                    "questionFamily": "matching",
                    "instruction": {"text": "Choose headings"},
                    "questions": q_b1,
                    "status": "published",
                },
                {
                    "_id": b2_id,
                    "passageId": p1_id,
                    "blockType": "true_false_not_given",
                    "questionFamily": "binary_judgement",
                    "instruction": {"text": "True / False / Not Given"},
                    "questions": q_b2,
                    "status": "published",
                },
                {
                    "_id": b3_id,
                    "passageId": p2_id,
                    "blockType": "summary_completion",
                    "questionFamily": "gap_fill",
                    "instruction": {"text": "Complete the summary", "maxWords": 2},
                    "questions": q_b3,
                    "status": "published",
                },
                {
                    "_id": b4_id,
                    "passageId": p3_id,
                    "blockType": "sentence_completion",
                    "questionFamily": "gap_fill",
                    "instruction": {"text": "Complete the sentences"},
                    "questions": q_b4,
                    "status": "published",
                },
            ]
        )

        # 3. Seed reading_tests referencing passages and blocks
        await db["reading_tests"].insert_one(
            {
                "_id": test_id,
                "title": "Cambridge 10 Academic Reading Test 1",
                "module": "academic",
                "status": "published",
                "passages": [
                    {
                        "passageId": p1_id,
                        "passageNumber": 1,
                        "blocks": [
                            {"blockId": b1_id, "order": 1},
                            {"blockId": b2_id, "order": 2},
                        ],
                    },
                    {
                        "passageId": p2_id,
                        "passageNumber": 2,
                        "blocks": [{"blockId": b3_id, "order": 1}],
                    },
                    {
                        "passageId": p3_id,
                        "passageNumber": 3,
                        "blocks": [{"blockId": b4_id, "order": 1}],
                    },
                ],
            }
        )

        # 4. Student starts Reading examination attempt
        student_id = f"usr_stu_read_{suffix}"
        token = create_access_token(student_id, f"student_{suffix}@reading.com", "student")
        headers = {"Authorization": f"Bearer {token}"}

        start_res = await async_client.post(
            "/api/v1/examinations/attempts/start",
            json={"testId": test_id, "section": "reading"},
            headers=headers,
        )
        assert start_res.status_code == 201
        start_data = start_res.json()["attempt"]
        attempt_id = start_data["id"]

        # Verify all 40 questions hydrated in sequential order
        questions = start_data["questions"]
        assert len(questions) == 40
        assert questions[0]["questionNumber"] == 1
        assert questions[0]["blockType"] == "matching_headings"
        assert questions[39]["questionNumber"] == 40

        # Verify confidential answer keys are stripped from public snapshot
        for q in questions:
            assert "acceptedAnswers" not in q
            assert "answer" not in q

        # 5. Student submits answers (provide 30 correct answers -> Band 7.0 in Academic Reading!)
        answers_payload = {}
        # First 6 correct
        for i in range(1, 7):
            answers_payload[f"rq{i}"] = f"heading_{i}"
        # Q7-Q13 correct (7 questions)
        for i in range(7, 14):
            answers_payload[f"rq{i}"] = "TRUE" if i % 2 == 0 else "FALSE"
        # Q14-Q26 correct (13 questions)
        for i in range(14, 27):
            answers_payload[f"rq{i}"] = f"answer_{i}"
        # Q27-Q30 correct (4 questions) -> Total 6 + 7 + 13 + 4 = 30 correct
        for i in range(27, 31):
            answers_payload[f"rq{i}"] = f"opt_{i}"

        # Submit attempt
        sub_res = await async_client.post(
            f"/api/v1/examinations/attempts/{attempt_id}/submit",
            json={"submitReason": "manual", "answers": answers_payload},
            headers=headers,
        )
        assert sub_res.status_code == 200
        sub_data = sub_res.json()["evaluation"]
        assert sub_data["rawScore"] == 30
        assert sub_data["totalQuestions"] == 40
        # In Academic Reading: 30 raw is Band 7.0!
        assert sub_data["bandScore"] == 7.0

    finally:
        # Clean up seeded fixture
        await db["reading_tests"].delete_one({"_id": test_id})
        await db["reading_passages"].delete_many({"_id": {"$in": [p1_id, p2_id, p3_id]}})
        await db["reading_blocks"].delete_many({"_id": {"$in": [b1_id, b2_id, b3_id, b4_id]}})


@pytest.mark.asyncio
async def test_assignment_examination_authorization_and_validation(async_client: AsyncClient):
    """Verify strict assignment validation when starting an exam:

    - Invalid assignment ID -> 404
    - Draft or archived assignment -> 409
    - Expired assignment deadline -> 409
    - Student not enrolled in assignment classroom -> 403
    - Content mismatch between assignment and request -> 400
    - Cross-organization access -> 403
    - Valid assignment -> 201 Created with assignmentId linked
    - Independent practice exam (no assignmentId) -> 201 Created
    """
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:6]
    teacher_id = f"usr_tea_{suffix}"
    student_enrolled = f"usr_stu_enrolled_{suffix}"
    student_not_enrolled = f"usr_stu_outsider_{suffix}"
    class_id = f"cls_{suffix}"
    org_a = f"org_{suffix}_a"
    org_b = f"org_{suffix}_b"

    token_enrolled = create_access_token(
        student_enrolled, "enrolled@test.com", "student", organization_id=org_a
    )
    token_enrolled_org_b = create_access_token(
        student_enrolled, "enrolled@test.com", "student", organization_id=org_b
    )
    token_outsider = create_access_token(
        student_not_enrolled, "outsider@test.com", "student", organization_id=org_a
    )
    headers_enrolled = {"Authorization": f"Bearer {token_enrolled}"}
    headers_enrolled_org_b = {"Authorization": f"Bearer {token_enrolled_org_b}"}
    headers_outsider = {"Authorization": f"Bearer {token_outsider}"}

    # Setup classroom and enrollment
    now = datetime.now(UTC)
    await db["classes"].insert_one(
        {
            "_id": class_id,
            "name": "IELTS Prep Class",
            "teacherId": teacher_id,
            "organizationId": org_a,
            "status": "active",
            "createdAt": now,
        }
    )
    await db["class_memberships"].insert_one(
        {
            "classId": class_id,
            "studentId": student_enrolled,
            "status": "active",
            "joinedAt": now,
        }
    )

    # Assignments
    valid_asg_id = f"asg_{suffix}_valid"
    expired_asg_id = f"asg_{suffix}_expired"
    draft_asg_id = f"asg_{suffix}_draft"
    mismatch_asg_id = f"asg_{suffix}_mismatch"

    await db["classroom_assignments"].insert_many(
        [
            {
                "_id": valid_asg_id,
                "classId": class_id,
                "teacherId": teacher_id,
                "organizationId": org_a,
                "title": "Cambridge 10 Test 1 Practice",
                "assignmentType": "listening",
                "contentRefId": "lc_cmbr_10_1",
                "dueAt": now + timedelta(days=2),
                "status": "published",
                "createdAt": now,
            },
            {
                "_id": expired_asg_id,
                "classId": class_id,
                "teacherId": teacher_id,
                "organizationId": org_a,
                "title": "Expired Homework",
                "assignmentType": "listening",
                "contentRefId": "lc_cmbr_10_1",
                "dueAt": now - timedelta(hours=1),
                "status": "published",
                "createdAt": now,
            },
            {
                "_id": draft_asg_id,
                "classId": class_id,
                "teacherId": teacher_id,
                "organizationId": org_a,
                "title": "Draft Homework",
                "assignmentType": "listening",
                "contentRefId": "lc_cmbr_10_1",
                "dueAt": now + timedelta(days=1),
                "status": "draft",
                "createdAt": now,
            },
            {
                "_id": mismatch_asg_id,
                "classId": class_id,
                "teacherId": teacher_id,
                "organizationId": org_a,
                "title": "Reading Homework",
                "assignmentType": "listening",
                "contentRefId": "different_test_id",
                "dueAt": now + timedelta(days=1),
                "status": "published",
                "createdAt": now,
            },
        ]
    )

    try:
        # 1. Non-existent assignment ID -> 404
        res_404 = await async_client.post(
            "/api/v1/examinations/attempts/start",
            json={"testId": "lc_cmbr_10_1", "assignmentId": "asg_non_existent"},
            headers=headers_enrolled,
        )
        assert res_404.status_code == 404

        # 2. Expired assignment -> 409
        res_expired = await async_client.post(
            "/api/v1/examinations/attempts/start",
            json={"testId": "lc_cmbr_10_1", "assignmentId": expired_asg_id},
            headers=headers_enrolled,
        )
        assert res_expired.status_code == 409

        # 3. Draft assignment -> 409
        res_draft = await async_client.post(
            "/api/v1/examinations/attempts/start",
            json={"testId": "lc_cmbr_10_1", "assignmentId": draft_asg_id},
            headers=headers_enrolled,
        )
        assert res_draft.status_code == 409

        # 4. Outsider student not enrolled in classroom -> 403
        res_outsider = await async_client.post(
            "/api/v1/examinations/attempts/start",
            json={"testId": "lc_cmbr_10_1", "assignmentId": valid_asg_id},
            headers=headers_outsider,
        )
        assert res_outsider.status_code == 403

        # 5. Content mismatch (requested test does not match assignment contentRefId) -> 400
        res_mismatch = await async_client.post(
            "/api/v1/examinations/attempts/start",
            json={"testId": "lc_cmbr_10_1", "assignmentId": mismatch_asg_id},
            headers=headers_enrolled,
        )
        assert res_mismatch.status_code == 400

        # Cross-organization attempt -> 403
        res_cross_org = await async_client.post(
            "/api/v1/examinations/attempts/start",
            json={
                "testId": "lc_cmbr_10_1",
                "assignmentId": valid_asg_id,
            },
            headers=headers_enrolled_org_b,
        )
        assert res_cross_org.status_code == 403

        # 6. Valid assignment start -> 201 Created
        res_valid = await async_client.post(
            "/api/v1/examinations/attempts/start",
            json={"testId": "lc_cmbr_10_1", "assignmentId": valid_asg_id},
            headers=headers_enrolled,
        )
        assert res_valid.status_code == 201
        assert res_valid.json()["attempt"]["id"] is not None

        # 7. Independent practice exam (assignmentId is None) -> 201 Created
        res_practice = await async_client.post(
            "/api/v1/examinations/attempts/start",
            json={"testId": "lc_cmbr_10_1"},
            headers=headers_outsider,
        )
        assert res_practice.status_code == 201

    finally:
        await db["classes"].delete_one({"_id": class_id})
        await db["class_memberships"].delete_one({"classId": class_id})
        await db["classroom_assignments"].delete_many(
            {"_id": {"$in": [valid_asg_id, expired_asg_id, draft_asg_id, mismatch_asg_id]}}
        )


@pytest.mark.asyncio
async def test_audio_delivery_compatibility_and_range_requests(async_client: AsyncClient):
    """Verify audio delivery compatibility:

    - Full stream 200 OK
    - Byte range partial content 206 Partial Content
    - Invalid range 416 Range Not Satisfiable
    - 404 for missing audio
    - Both /api/v1/listening-blocks/{id}/audio and /api/v1/examinations/audio/{id}
    """
    db = db_manager.get_database()
    audio_id = f"audio_test_{uuid.uuid4().hex[:6]}"
    sample_mp3_data = b"ID3\x03\x00\x00\x00\x00\x00#" + (b"\xff\xfb\x90\x00" * 300)
    total_len = len(sample_mp3_data)

    await db["listening_audios"].insert_one(
        {
            "_id": audio_id,
            "mimeType": "audio/mpeg",
            "originalFileName": "sample_track.mp3",
            "fileSizeBytes": total_len,
            "audioData": sample_mp3_data,
        }
    )

    try:
        # 1. Full audio stream (legacy endpoint)
        res_full = await async_client.get(f"/api/v1/listening-blocks/{audio_id}/audio")
        assert res_full.status_code == 200
        assert res_full.headers["Content-Type"] == "audio/mpeg"
        assert res_full.headers["Accept-Ranges"] == "bytes"
        assert res_full.headers["Content-Length"] == str(total_len)
        assert len(res_full.content) == total_len

        # 2. Byte Range request (206 Partial Content)
        res_range = await async_client.get(
            f"/api/v1/listening-blocks/{audio_id}/audio",
            headers={"Range": "bytes=0-99"},
        )
        assert res_range.status_code == 206
        assert res_range.headers["Content-Range"] == f"bytes 0-99/{total_len}"
        assert res_range.headers["Content-Length"] == "100"
        assert len(res_range.content) == 100
        assert res_range.content == sample_mp3_data[:100]

        # 3. Clean REST endpoint (/api/v1/examinations/audio/{audio_id})
        res_exam_audio = await async_client.get(
            f"/api/v1/examinations/audio/{audio_id}",
            headers={"Range": "bytes=100-199"},
        )
        assert res_exam_audio.status_code == 206
        assert len(res_exam_audio.content) == 100
        assert res_exam_audio.content == sample_mp3_data[100:200]

        # 4. Invalid range -> 416
        res_invalid_range = await async_client.get(
            f"/api/v1/listening-blocks/{audio_id}/audio",
            headers={"Range": f"bytes={total_len + 500}-{total_len + 1000}"},
        )
        assert res_invalid_range.status_code == 416

        # 5. Non-existent audio -> 404
        res_404 = await async_client.get("/api/v1/listening-blocks/non_existent_audio_id/audio")
        assert res_404.status_code == 404

    finally:
        await db["listening_audios"].delete_one({"_id": audio_id})


@pytest.mark.asyncio
async def test_teacher_examination_review_endpoints(async_client: AsyncClient):
    """Verify teacher examination review workflows:

    - Teacher views class student attempts
    - Teacher views student attempt details
    - Teacher views assignment aggregated results
    - Unauthorized teacher denied access (403)
    """
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:6]
    teacher_id = f"usr_tea_{suffix}"
    outsider_teacher_id = f"usr_tea_outsider_{suffix}"
    student_id = f"usr_stu_{suffix}"
    class_id = f"cls_{suffix}"
    asg_id = f"asg_{suffix}"
    test_id = f"lc_teacher_review_{suffix}"

    token_teacher = create_access_token(teacher_id, "teacher@test.com", "teacher")
    token_outsider = create_access_token(outsider_teacher_id, "outsider_t@test.com", "teacher")
    token_student = create_access_token(student_id, "student@test.com", "student")

    headers_teacher = {"Authorization": f"Bearer {token_teacher}"}
    headers_outsider = {"Authorization": f"Bearer {token_outsider}"}
    headers_student = {"Authorization": f"Bearer {token_student}"}

    now = datetime.now(UTC)
    # Setup classroom & enrollment
    await db["classes"].insert_one(
        {
            "_id": class_id,
            "name": "Advanced IELTS",
            "teacherId": teacher_id,
            "status": "active",
            "createdAt": now,
        }
    )
    await db["class_memberships"].insert_one(
        {
            "classId": class_id,
            "studentId": student_id,
            "status": "active",
            "joinedAt": now,
        }
    )
    await db["classroom_assignments"].insert_one(
        {
            "_id": asg_id,
            "classId": class_id,
            "teacherId": teacher_id,
            "title": "Cambridge 10 Full Test",
            "assignmentType": "listening",
            "contentRefId": test_id,
            "dueAt": now + timedelta(days=5),
            "status": "published",
            "createdAt": now,
        }
    )

    try:
        await db["users"].insert_one(
            {
                "_id": student_id,
                "role": "student",
                "email": f"{student_id}@example.com",
                "isActive": True,
            }
        )
        await db["listening_blocks"].insert_one(
            {
                "_id": test_id,
                "blockType": "note_completion",
                "display": {"title": "Teacher review fixture"},
                "questions": [{"id": "q1", "number": 1, "answer": ["Ardleigh"]}],
            }
        )
        start_res = await async_client.post(
            "/api/v1/examinations/attempts/start",
            json={"testId": test_id, "assignmentId": asg_id},
            headers=headers_student,
        )
        assert start_res.status_code == 201, start_res.text
        attempt_id = start_res.json()["attempt"]["id"]
        submit_res = await async_client.post(
            f"/api/v1/examinations/attempts/{attempt_id}/submit",
            json={"submitReason": "manual", "answers": {"q1": "Ardleigh"}},
            headers=headers_student,
        )
        assert submit_res.status_code == 200, submit_res.text

        # 1. Teacher views student attempts in class
        res_class_attempts = await async_client.get(
            f"/api/v1/teacher/classes/{class_id}/students/{student_id}/attempts",
            headers=headers_teacher,
        )
        assert res_class_attempts.status_code == 200
        data = res_class_attempts.json()
        assert data["studentId"] == student_id
        assert data["count"] >= 1
        assert data["attempts"][0]["id"] == attempt_id

        directory = await async_client.get(
            f"/api/v1/teacher/students/{student_id}/attempts", headers=headers_teacher
        )
        assert directory.status_code == 200
        assert directory.json()["attempts"][0]["id"] == attempt_id

        # 2. Teacher views single attempt detail
        res_detail = await async_client.get(
            f"/api/v1/teacher/students/{student_id}/attempts/{attempt_id}",
            headers=headers_teacher,
        )
        assert res_detail.status_code == 200
        detail_data = res_detail.json()["attempt"]
        assert detail_data["id"] == attempt_id
        assert detail_data["evaluation"]["rawScore"] == 1
        canonical = await async_client.get(
            f"/api/v1/examinations/teacher/attempts/{attempt_id}", headers=headers_teacher
        )
        assert canonical.status_code == 200
        assert canonical.json()["evaluation"]["rawScore"] == 1

        # 3. Teacher views assignment results aggregate
        res_asg_results = await async_client.get(
            f"/api/v1/examinations/teacher/classes/{class_id}/assignments/{asg_id}/results",
            headers=headers_teacher,
        )
        assert res_asg_results.status_code == 200
        asg_data = res_asg_results.json()
        assert asg_data["assignmentId"] == asg_id
        assert asg_data["totalAttempts"] >= 1
        assert asg_data["completedAttempts"] >= 1

        # 4. Outsider teacher cannot view class attempts -> 403
        res_denied = await async_client.get(
            f"/api/v1/teacher/classes/{class_id}/students/{student_id}/attempts",
            headers=headers_outsider,
        )
        assert res_denied.status_code == 403

    finally:
        await db["users"].delete_one({"_id": student_id})
        await db["listening_blocks"].delete_one({"_id": test_id})
        await db["classes"].delete_one({"_id": class_id})
        await db["class_memberships"].delete_one({"classId": class_id})
        await db["classroom_assignments"].delete_one({"_id": asg_id})
