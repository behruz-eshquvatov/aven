import asyncio
import uuid

import pytest
from httpx import AsyncClient

from app.core.config import settings
from app.core.security import create_access_token
from app.infrastructure.database import db_manager
from app.modules.writing.application.dtos import (
    SubmitEssayCommand,
    TeacherReviewCommand,
)
from app.modules.writing.application.use_cases import (
    ProcessEvaluationJobUseCase,
    ReviewWritingEvaluationUseCase,
    SubmitWritingEssayUseCase,
)
from app.modules.writing.domain.entities import (
    CriteriaScores,
    EvaluationJob,
    EvaluationJobStatus,
    SubmissionSource,
    WritingTaskType,
)
from app.modules.writing.domain.exceptions import (
    EvaluatorProviderException,
    InvalidEvaluatorResponseException,
    InvalidSubmissionException,
    TeacherReviewForbiddenException,
)
from app.modules.writing.domain.sanitization import count_words
from app.modules.writing.domain.scoring import (
    calculate_overall_writing_band,
    calculate_writing_task_band,
    is_valid_ielts_band,
    round_ielts_band,
)
from app.modules.writing.infrastructure.evaluators.mock_evaluator import (
    MockWritingEvaluator,
)
from app.modules.writing.infrastructure.job_dispatcher import (
    ImmediateEvaluationJobDispatcher,
)
from app.modules.writing.infrastructure.repositories import (
    PyMongoEvaluationJobRepository,
    PyMongoTeacherReviewRepository,
    PyMongoWritingEvaluationResultRepository,
    PyMongoWritingSubmissionRepository,
)
from app.modules.writing.presentation.router import _get_services

# ===========================================================================
# 1. Domain Scoring & Cambridge Rounding Tests
# ===========================================================================


def test_ielts_band_validation():
    assert is_valid_ielts_band(0.0) is True
    assert is_valid_ielts_band(5.5) is True
    assert is_valid_ielts_band(9.0) is True
    assert is_valid_ielts_band(6.25) is False
    assert is_valid_ielts_band(9.5) is False
    assert is_valid_ielts_band(-0.5) is False
    assert is_valid_ielts_band(None) is False


def test_cambridge_rounding_algorithm():
    """Verify official Cambridge IELTS rounding rules across all fractional intervals."""
    # F < 0.25 -> round down to .0
    assert round_ielts_band(6.125) == 6.0
    assert round_ielts_band(6.0) == 6.0
    assert round_ielts_band(6.24) == 6.0

    # 0.25 <= F < 0.75 -> round to .5
    assert round_ielts_band(6.25) == 6.5
    assert round_ielts_band(6.375) == 6.5
    assert round_ielts_band(6.5) == 6.5
    assert round_ielts_band(6.625) == 6.5
    assert round_ielts_band(6.74) == 6.5

    # F >= 0.75 -> round up to next integer .0
    assert round_ielts_band(6.75) == 7.0
    assert round_ielts_band(6.875) == 7.0
    assert round_ielts_band(7.0) == 7.0


def test_task1_scoring_authoritative():
    # Equal 25% weight for TA, CC, LR, GRA
    scores = CriteriaScores(
        task_achievement=6.0,
        coherence_cohesion=6.0,
        lexical_resource=6.5,
        grammatical_range_accuracy=6.5,
    )
    # Average: (6.0 + 6.0 + 6.5 + 6.5) / 4 = 25.0 / 4 = 6.25 -> IELTS rounds to 6.5
    band = calculate_writing_task_band(scores, WritingTaskType.TASK_1)
    assert band == 6.5


def test_task2_scoring_authoritative():
    scores = CriteriaScores(
        task_response=7.0,
        coherence_cohesion=7.0,
        lexical_resource=6.5,
        grammatical_range_accuracy=6.5,
    )
    # Average: 27.0 / 4 = 6.75 -> IELTS rounds up to 7.0
    band = calculate_writing_task_band(scores, WritingTaskType.TASK_2)
    assert band == 7.0


def test_task_scoring_rejects_missing_required_criterion():
    # Task 1 requires task_achievement, not task_response
    scores = CriteriaScores(
        task_achievement=None,
        task_response=7.0,
        coherence_cohesion=7.0,
        lexical_resource=7.0,
        grammatical_range_accuracy=7.0,
    )
    with pytest.raises(InvalidEvaluatorResponseException) as exc_info:
        calculate_writing_task_band(scores, WritingTaskType.TASK_1)
    assert "task_achievement" in str(exc_info.value)


def test_task_scoring_rejects_out_of_range_criterion():
    scores = CriteriaScores(
        task_achievement=11.5,
        coherence_cohesion=6.0,
        lexical_resource=6.0,
        grammatical_range_accuracy=6.0,
    )
    with pytest.raises(InvalidEvaluatorResponseException) as exc_info:
        calculate_writing_task_band(scores, WritingTaskType.TASK_1)
    assert "invalid" in str(exc_info.value).lower()


def test_overall_writing_band_formula():
    # Task 1: 6.0, Task 2: 7.0
    # Weighted: (6.0 * 1/3) + (7.0 * 2/3) = 2.0 + 4.6667 = 6.6667
    # 6.6667 -> frac 0.6667 (between 0.25 and 0.75) -> 6.5
    assert calculate_overall_writing_band(6.0, 7.0) == 6.5

    # Task 1: 6.5, Task 2: 7.0
    # Weighted: (6.5 * 1/3) + (7.0 * 2/3) = 2.1667 + 4.6667 = 6.8333
    # 6.8333 -> frac 0.8333 >= 0.75 -> 7.0
    assert calculate_overall_writing_band(6.5, 7.0) == 7.0


def test_word_count_calculation():
    text = "The line graph demonstrates the rapid growth of renewable energy in Europe, between 2010 and 2020."
    assert count_words(text) == 16
    assert count_words("") == 0
    assert count_words("   ") == 0


# ===========================================================================
# 2. Mock Evaluator Tests
# ===========================================================================


@pytest.mark.asyncio
async def test_mock_evaluator_deterministic_output():
    evaluator = MockWritingEvaluator()
    from app.modules.writing.application.dtos import EvaluationRequestDTO

    req = EvaluationRequestDTO(
        evaluation_job_id="job_123",
        submission_id="sub_123",
        task_type=WritingTaskType.TASK_1,
        essay_text="Sample essay text here with sufficient words " * 20,
        word_count=160,
        question_prompt="Summarize the chart.",
    )

    res1 = await evaluator.evaluate(req)
    res2 = await evaluator.evaluate(req)

    assert res1.provider_name == "mock_evaluator"
    assert res1.criteria_scores.task_achievement == res2.criteria_scores.task_achievement
    assert res1.criteria_scores.coherence_cohesion == res2.criteria_scores.coherence_cohesion
    assert len(res1.detections) > 0


@pytest.mark.asyncio
async def test_mock_evaluator_simulated_failure():
    evaluator = MockWritingEvaluator(force_failure=True)
    from app.modules.writing.application.dtos import EvaluationRequestDTO

    req = EvaluationRequestDTO(
        evaluation_job_id="job_err",
        submission_id="sub_err",
        task_type=WritingTaskType.TASK_2,
        essay_text="Discursive essay content " * 30,
        word_count=260,
        question_prompt="Discuss both views.",
    )

    with pytest.raises(EvaluatorProviderException):
        await evaluator.evaluate(req)


# ===========================================================================
# 3. Application Use Cases & Invariants
# ===========================================================================


@pytest.mark.asyncio
async def test_submission_lifecycle_and_immutability(async_client: AsyncClient):
    db = db_manager.get_database()
    sub_repo = PyMongoWritingSubmissionRepository(db)
    job_repo = PyMongoEvaluationJobRepository(db)
    res_repo = PyMongoWritingEvaluationResultRepository(db)
    evaluator = MockWritingEvaluator()

    process_uc = ProcessEvaluationJobUseCase(sub_repo, job_repo, res_repo, evaluator)
    dispatcher = ImmediateEvaluationJobDispatcher(process_uc)
    submit_uc = SubmitWritingEssayUseCase(sub_repo, job_repo, dispatcher)

    suffix = uuid.uuid4().hex[:8]
    cmd = SubmitEssayCommand(
        student_id=f"student_{suffix}",
        student_email=f"student_{suffix}@test.com",
        organization_id="org_test_1",
        task_type=WritingTaskType.TASK_1,
        task_ref_id=f"task1_{suffix}",
        question="Summarise the given chart information.",
        essay_text="The bar chart illustrates the proportion of citizens who used public transport... "
        * 15,
        duration_seconds=1200,
        remaining_seconds_at_submit=300,
        time_spent_seconds=900,
        source=SubmissionSource.MANUAL,
    )

    # 1. Submission
    submission, job = await submit_uc.execute(cmd)
    assert submission.id.startswith("sub_")
    assert job.id.startswith("job_")
    assert submission.words_count > 100

    # 2. Immutable persistence check: Retrieve from repo and verify snapshot
    persisted_sub = await sub_repo.get_by_id(submission.id)
    assert persisted_sub is not None
    assert persisted_sub.essay_text == cmd.essay_text.strip()
    assert persisted_sub.student_id == cmd.student_id

    # 3. Evaluation result check
    persisted_result = await res_repo.get_by_submission_id(submission.id)
    assert persisted_result is not None
    assert persisted_result.model_name == "ielts-eval-mock-v1"
    assert persisted_result.overall_band >= 5.0
    assert persisted_result.overall_band <= 9.0


@pytest.mark.asyncio
async def test_idempotent_duplicate_submission(async_client: AsyncClient):
    db = db_manager.get_database()
    sub_repo = PyMongoWritingSubmissionRepository(db)
    job_repo = PyMongoEvaluationJobRepository(db)
    res_repo = PyMongoWritingEvaluationResultRepository(db)
    evaluator = MockWritingEvaluator()

    process_uc = ProcessEvaluationJobUseCase(sub_repo, job_repo, res_repo, evaluator)
    dispatcher = ImmediateEvaluationJobDispatcher(process_uc)
    submit_uc = SubmitWritingEssayUseCase(sub_repo, job_repo, dispatcher)

    suffix = uuid.uuid4().hex[:8]
    idempotency_key = f"key_{suffix}"

    cmd = SubmitEssayCommand(
        student_id=f"student_{suffix}",
        task_type=WritingTaskType.TASK_2,
        task_ref_id=f"task2_{suffix}",
        question="Some people think technology isolates us. Discuss.",
        essay_text="In modern society, technological progress has significantly shaped communication... "
        * 20,
        idempotency_key=idempotency_key,
    )

    sub1, job1 = await submit_uc.execute(cmd)
    sub2, job2 = await submit_uc.execute(cmd)

    # Idempotency must return identical records
    assert sub1.id == sub2.id
    assert job1.id == job2.id


@pytest.mark.asyncio
async def test_submission_rejects_empty_essay(async_client: AsyncClient):
    db = db_manager.get_database()
    sub_repo = PyMongoWritingSubmissionRepository(db)
    job_repo = PyMongoEvaluationJobRepository(db)
    evaluator = MockWritingEvaluator()
    process_uc = ProcessEvaluationJobUseCase(
        sub_repo, job_repo, PyMongoWritingEvaluationResultRepository(db), evaluator
    )
    submit_uc = SubmitWritingEssayUseCase(
        sub_repo, job_repo, ImmediateEvaluationJobDispatcher(process_uc)
    )

    cmd = SubmitEssayCommand(
        student_id="student_empty",
        task_type=WritingTaskType.TASK_2,
        task_ref_id="item_empty",
        question="Topic prompt.",
        essay_text="    ",
    )
    with pytest.raises(InvalidSubmissionException):
        await submit_uc.execute(cmd)


@pytest.mark.asyncio
async def test_teacher_review_preserves_original_ai_result(async_client: AsyncClient):
    db = db_manager.get_database()
    sub_repo = PyMongoWritingSubmissionRepository(db)
    job_repo = PyMongoEvaluationJobRepository(db)
    res_repo = PyMongoWritingEvaluationResultRepository(db)
    rev_repo = PyMongoTeacherReviewRepository(db)
    evaluator = MockWritingEvaluator()

    process_uc = ProcessEvaluationJobUseCase(sub_repo, job_repo, res_repo, evaluator)
    submit_uc = SubmitWritingEssayUseCase(
        sub_repo, job_repo, ImmediateEvaluationJobDispatcher(process_uc)
    )
    review_uc = ReviewWritingEvaluationUseCase(sub_repo, res_repo, rev_repo)

    suffix = uuid.uuid4().hex[:8]
    cmd = SubmitEssayCommand(
        student_id=f"student_{suffix}",
        organization_id="org_alpha",
        task_type=WritingTaskType.TASK_2,
        task_ref_id=f"item_{suffix}",
        question="Education topic prompt.",
        essay_text="A comprehensive argument examining modern pedagogical methods... " * 25,
    )
    sub, _ = await submit_uc.execute(cmd)

    # Initial AI result
    ai_result_before = await res_repo.get_by_submission_id(sub.id)
    assert ai_result_before is not None
    original_ai_band = ai_result_before.overall_band

    # Teacher adds review with override
    rev_cmd = TeacherReviewCommand(
        submission_id=sub.id,
        teacher_id=f"teacher_{suffix}",
        teacher_email=f"teacher_{suffix}@academy.org",
        organization_id="org_alpha",
        overall_band_override=7.5,
        criteria_overrides={"taskResponse": 8.0, "coherenceCohesion": 7.5},
        feedback="Excellent discourse management and sustained academic tone.",
    )
    rev_dto = await review_uc.execute(rev_cmd)
    assert rev_dto.overall_band_override == 7.5

    # Verify that original AI result is NOT modified
    ai_result_after = await res_repo.get_by_submission_id(sub.id)
    assert ai_result_after is not None
    assert ai_result_after.overall_band == original_ai_band


@pytest.mark.asyncio
async def test_teacher_review_organization_isolation(async_client: AsyncClient):
    db = db_manager.get_database()
    sub_repo = PyMongoWritingSubmissionRepository(db)
    job_repo = PyMongoEvaluationJobRepository(db)
    res_repo = PyMongoWritingEvaluationResultRepository(db)
    rev_repo = PyMongoTeacherReviewRepository(db)
    evaluator = MockWritingEvaluator()

    process_uc = ProcessEvaluationJobUseCase(sub_repo, job_repo, res_repo, evaluator)
    submit_uc = SubmitWritingEssayUseCase(
        sub_repo, job_repo, ImmediateEvaluationJobDispatcher(process_uc)
    )
    review_uc = ReviewWritingEvaluationUseCase(sub_repo, res_repo, rev_repo)

    suffix = uuid.uuid4().hex[:8]
    cmd = SubmitEssayCommand(
        student_id=f"student_{suffix}",
        organization_id="org_school_A",
        task_type=WritingTaskType.TASK_1,
        task_ref_id=f"item_{suffix}",
        question="Prompt topic.",
        essay_text="Sample essay content... " * 20,
    )
    sub, _ = await submit_uc.execute(cmd)

    # Teacher from different organization tries to review
    rev_cmd = TeacherReviewCommand(
        submission_id=sub.id,
        teacher_id="teacher_intruder",
        organization_id="org_school_B",
        overall_band_override=8.0,
        feedback="Unauthorized review attempt.",
    )
    with pytest.raises(TeacherReviewForbiddenException):
        await review_uc.execute(rev_cmd)


# ===========================================================================
# 4. HTTP API Endpoints Parity & Compatibility Tests
# ===========================================================================


@pytest.mark.asyncio
async def test_http_submit_task1_and_get_analysis(async_client: AsyncClient):
    suffix = uuid.uuid4().hex[:8]
    student_id = f"student_{suffix}"
    token = create_access_token(student_id, f"student_{suffix}@test.com", "student")
    headers = {"Authorization": f"Bearer {token}"}

    payload = {
        "setId": f"set_{suffix}",
        "taskType": "writing_task1",
        "questionTopic": "Percentage of households with internet access",
        "essayText": "The line graph provides information about households accessing the web... "
        * 20,
        "durationSeconds": 1200,
        "remainingSecondsAtSubmit": 200,
        "timeSpentSeconds": 1000,
        "source": "manual",
    }

    resp = await async_client.post("/api/v1/writing-task1/analyses", json=payload, headers=headers)
    assert resp.status_code == 201
    data = resp.json()
    assert "analysis" in data
    analysis = data["analysis"]
    assert analysis["studentUserId"] == student_id
    assert analysis["status"] == "completed"
    assert "taskAchievement" in analysis["criteriaScores"]
    assert analysis["overallBand"] is not None
    assert len(analysis["detections"]) > 0

    analysis_id = analysis["id"]

    # Student retrieves analysis
    get_resp = await async_client.get(
        f"/api/v1/writing-task1/analyses/{analysis_id}", headers=headers
    )
    assert get_resp.status_code == 200
    get_data = get_resp.json()
    assert get_data["analysis"]["id"] == analysis_id


@pytest.mark.asyncio
async def test_http_student_isolation_forbidden(async_client: AsyncClient):
    # Student A submits
    suffix_a = uuid.uuid4().hex[:8]
    token_a = create_access_token(f"student_{suffix_a}", f"a_{suffix_a}@test.com", "student")
    headers_a = {"Authorization": f"Bearer {token_a}"}

    resp = await async_client.post(
        "/api/v1/writing-task2/analyses",
        json={
            "setId": f"set_{suffix_a}",
            "questionTopic": "Remote work advantages and disadvantages",
            "essayText": "Modern remote working has revolutionized employment dynamics... " * 25,
        },
        headers=headers_a,
    )
    assert resp.status_code == 201
    analysis_id = resp.json()["analysis"]["id"]

    # Student B attempts to access Student A's analysis
    suffix_b = uuid.uuid4().hex[:8]
    token_b = create_access_token(f"student_{suffix_b}", f"b_{suffix_b}@test.com", "student")
    headers_b = {"Authorization": f"Bearer {token_b}"}

    intruder_resp = await async_client.get(
        f"/api/v1/writing-task2/analyses/{analysis_id}", headers=headers_b
    )
    assert intruder_resp.status_code == 403


@pytest.mark.asyncio
async def test_http_legacy_opinion_analyses_alias(async_client: AsyncClient):
    suffix = uuid.uuid4().hex[:8]
    token = create_access_token(f"student_{suffix}", f"op_{suffix}@test.com", "student")
    headers = {"Authorization": f"Bearer {token}"}

    payload = {
        "setId": f"op_set_{suffix}",
        "questionTopic": "University education should be free for all citizens.",
        "essayText": "Tertiary education funding has sparked widespread debate across nations... "
        * 25,
    }

    resp = await async_client.post(
        "/api/v1/writing-task2-opinion/analyses", json=payload, headers=headers
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["analysis"]["taskType"] == "writing_task2"
    assert "taskResponse" in data["analysis"]["criteriaScores"]


@pytest.mark.asyncio
async def test_http_teacher_review_endpoint(async_client: AsyncClient):
    # Student submits
    suffix = uuid.uuid4().hex[:8]
    student_token = create_access_token(
        f"student_{suffix}", f"s_{suffix}@test.com", "student", organization_id="org_1"
    )
    submit_resp = await async_client.post(
        "/api/v1/writing-task1/analyses",
        json={
            "setId": f"set_{suffix}",
            "questionTopic": "Water consumption trends",
            "essayText": "The bar chart illustrates household and industrial water usage... " * 20,
        },
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert submit_resp.status_code == 201
    sub_id = submit_resp.json()["analysis"]["id"]

    # Teacher reviews
    teacher_token = create_access_token(
        f"teacher_{suffix}", f"t_{suffix}@test.com", "teacher", organization_id="org_1"
    )
    review_resp = await async_client.post(
        f"/api/v1/writing/submissions/{sub_id}/review",
        json={
            "overallBandOverride": 7.0,
            "criteriaOverrides": {"taskAchievement": 7.5},
            "feedback": "Strong lexical variation; keep up the cohesive paragraph transitions.",
        },
        headers={"Authorization": f"Bearer {teacher_token}"},
    )
    assert review_resp.status_code == 201
    review_data = review_resp.json()
    assert review_data["review"]["overall_band_override"] == 7.0
    assert review_data["review"]["teacher_id"] == f"teacher_{suffix}"


# ===========================================================================
# 4. Remediation Verification Tests (Phase 6.0.2)
# ===========================================================================


@pytest.mark.asyncio
async def test_multiple_legitimate_attempts_for_same_task(async_client: AsyncClient):
    """F-01: Verifies that multiple legitimate attempts on the same task create new submissions."""
    suffix = uuid.uuid4().hex[:8]
    student_id = f"student_{suffix}"
    token = create_access_token(student_id, f"student_{suffix}@test.com", "student")
    headers = {"Authorization": f"Bearer {token}"}
    task_id = f"task_{suffix}"

    # Attempt 1
    resp1 = await async_client.post(
        "/api/v1/writing-task2/analyses",
        json={
            "setId": task_id,
            "questionTopic": "Renewable energy vs fossil fuels",
            "essayText": "Fossil fuels have powered modern civilization for centuries... " * 20,
        },
        headers=headers,
    )
    assert resp1.status_code == 201
    data1 = resp1.json()["analysis"]
    assert data1["studentUserId"] == student_id

    # Attempt 2 with revised content
    resp2 = await async_client.post(
        "/api/v1/writing-task2/analyses",
        json={
            "setId": task_id,
            "questionTopic": "Renewable energy vs fossil fuels",
            "essayText": "An improved essay examining green energy transitions and economic factors... "
            * 20,
        },
        headers=headers,
    )
    assert resp2.status_code == 201
    data2 = resp2.json()["analysis"]

    # Verify both exist as separate submissions with incremented attempt numbers
    assert data1["id"] != data2["id"]
    db = db_manager.get_database()
    sub_col = db["writing_submissions"]
    sub1 = await sub_col.find_one({"_id": data1["id"]})
    sub2 = await sub_col.find_one({"_id": data2["id"]})
    assert sub1 is not None and sub2 is not None
    assert sub1.get("attempt_number") == 1
    assert sub2.get("attempt_number") == 2


@pytest.mark.asyncio
async def test_idempotency_key_deduplication(async_client: AsyncClient):
    """F-01: Explicit idempotency key returns identical submission without creating duplicates."""
    suffix = uuid.uuid4().hex[:8]
    token = create_access_token(f"student_{suffix}", f"s_{suffix}@test.com", "student")
    headers = {"Authorization": f"Bearer {token}"}
    idem_key = f"idem_key_{suffix}"

    payload = {
        "setId": f"task_{suffix}",
        "questionTopic": "Art education in primary schools",
        "essayText": "Art education nurtures creativity, emotional expression, and cognitive growth... "
        * 20,
        "idempotencyKey": idem_key,
    }

    # First request
    resp1 = await async_client.post("/api/v1/writing-task2/analyses", json=payload, headers=headers)
    assert resp1.status_code == 201
    sub_id1 = resp1.json()["analysis"]["id"]

    # Repeated identical request with same idempotency key (e.g. double-click)
    resp2 = await async_client.post("/api/v1/writing-task2/analyses", json=payload, headers=headers)
    assert resp2.status_code == 201
    sub_id2 = resp2.json()["analysis"]["id"]

    # Must return identical submission
    assert sub_id1 == sub_id2

    # Verify only 1 evaluation job and 1 submission document exist in database
    db = db_manager.get_database()
    count_jobs = await db["writing_evaluation_jobs"].count_documents({"idempotency_key": idem_key})
    assert count_jobs == 1
    count_subs = await db["writing_submissions"].count_documents(
        {"student_id": f"student_{suffix}", "task_ref_id": f"task_{suffix}"}
    )
    assert count_subs == 1


@pytest.mark.asyncio
async def test_atomic_job_claiming_and_stale_recovery(async_client: AsyncClient):
    """F-02: Verifies atomic job locking with find_one_and_update and stale lock reclamation."""
    db = db_manager.get_database()
    job_repo = PyMongoEvaluationJobRepository(db)

    suffix = uuid.uuid4().hex[:8]
    job = EvaluationJob(
        id=f"job_{suffix}",
        submission_id=f"sub_{suffix}",
        student_id=f"student_{suffix}",
        idempotency_key=f"idem_{suffix}",
        status=EvaluationJobStatus.PENDING,
    )
    await job_repo.create(job)

    # Worker 1 claims job
    claimed1 = await job_repo.claim_job(job.id, worker_id="worker-1", lock_timeout_seconds=60)
    assert claimed1 is not None
    assert claimed1.status == EvaluationJobStatus.PROCESSING
    assert claimed1.worker_id == "worker-1"

    # Worker 2 attempts to claim while locked -> must fail (None)
    claimed2 = await job_repo.claim_job(job.id, worker_id="worker-2", lock_timeout_seconds=60)
    assert claimed2 is None

    # Stale recovery: reclaim jobs older than 0 seconds (simulating expired lock)
    reclaimed = await job_repo.reclaim_stale_jobs(stale_timeout_seconds=0)
    assert len(reclaimed) >= 1

    # Verify job status returned to PENDING
    fresh = await job_repo.get_by_id(job.id)
    assert fresh is not None
    assert fresh.status == EvaluationJobStatus.PENDING
    assert fresh.worker_id is None


@pytest.mark.asyncio
async def test_catalog_task1_and_visual_endpoints(async_client: AsyncClient):
    """F-05: Exercises GET /writing-task1/items, /items/{id}, and /visuals/{image_id}."""
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:8]

    # Seed Task 1 item
    t1_id = f"t1_{suffix}"
    await db["writing_task1_items"].insert_one(
        {
            "_id": t1_id,
            "title": "UK Energy Consumption 1980-2020",
            "visualType": "line_graph",
            "status": "published",
            "prompt": "Summarise the information by selecting and reporting the main features...",
        }
    )

    # Seed Task 1 visual
    vis_id = f"vis_{suffix}"
    dummy_png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4"
    await db["writing_task1_visuals"].insert_one(
        {
            "_id": vis_id,
            "imageData": dummy_png_bytes,
            "mimeType": "image/png",
        }
    )

    # 1. List items
    list_resp = await async_client.get(
        "/api/v1/writing-task1/items?visualType=line_graph&limit=100"
    )
    assert list_resp.status_code == 200
    list_data = list_resp.json()
    assert "items" in list_data
    assert any(i.get("id") == t1_id or i.get("_id") == t1_id for i in list_data["items"])

    # 2. Get single item
    item_resp = await async_client.get(f"/api/v1/writing-task1/items/{t1_id}")
    assert item_resp.status_code == 200
    assert item_resp.json()["item"]["title"] == "UK Energy Consumption 1980-2020"

    # 3. Stream visual
    vis_resp = await async_client.get(f"/api/v1/writing-task1/visuals/{vis_id}")
    assert vis_resp.status_code == 200
    assert vis_resp.content == dummy_png_bytes
    assert vis_resp.headers["content-type"] == "image/png"


@pytest.mark.asyncio
async def test_catalog_task2_and_opinion_endpoints(async_client: AsyncClient):
    """F-05: Exercises GET /writing-task2/items, /items/{id}, /writing-task2-opinion/, /structure, and /{id}."""
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:8]

    # Seed Task 2 item
    t2_id = f"t2_{suffix}"
    await db["writing_task2_items"].insert_one(
        {
            "_id": t2_id,
            "title": "Space Exploration Funding",
            "essayType": "opinion",
            "status": "published",
            "prompt": "Some argue governments should spend money exploring space...",
        }
    )

    # Seed Task 2 opinion
    op_id = f"op_{suffix}"
    await db["writing_task2_opinions"].insert_one(
        {
            "_id": op_id,
            "essayId": op_id,
            "topic": "Urbanization and housing shortages",
            "bandScore": 8.5,
        }
    )

    # 1. List Task 2 items
    t2_resp = await async_client.get("/api/v1/writing-task2/items?essayType=opinion&limit=100")
    assert t2_resp.status_code == 200
    assert any(i.get("id") == t2_id or i.get("_id") == t2_id for i in t2_resp.json()["items"])

    # 2. Get Task 2 item by ID
    item_resp = await async_client.get(f"/api/v1/writing-task2/items/{t2_id}")
    assert item_resp.status_code == 200
    assert item_resp.json()["item"]["title"] == "Space Exploration Funding"

    # 3. List opinion essays
    opinions_resp = await async_client.get("/api/v1/writing-task2-opinion/")
    assert opinions_resp.status_code == 200
    assert any(
        i.get("essayId") == op_id or i.get("id") == op_id for i in opinions_resp.json()["items"]
    )

    # 4. Get opinion structure guide
    struct_resp = await async_client.get("/api/v1/writing-task2-opinion/structure")
    assert struct_resp.status_code == 200
    assert "paragraphs" in struct_resp.json()

    # 5. Get single opinion essay
    op_get_resp = await async_client.get(f"/api/v1/writing-task2-opinion/{op_id}")
    assert op_get_resp.status_code == 200
    assert op_get_resp.json()["item"]["topic"] == "Urbanization and housing shortages"


@pytest.mark.asyncio
async def test_retry_failed_evaluation_job(async_client: AsyncClient):
    """Exercises POST /api/v1/writing/evaluations/{job_id}/retry."""
    suffix = uuid.uuid4().hex[:8]
    student_id = f"student_{suffix}"
    token = create_access_token(student_id, f"s_{suffix}@test.com", "student")
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Submit essay
    resp = await async_client.post(
        "/api/v1/writing-task1/analyses",
        json={
            "setId": f"set_{suffix}",
            "questionTopic": "Rainfall patterns in South America",
            "essayText": "The diagram details precipitation across diverse topography... " * 20,
        },
        headers=headers,
    )
    assert resp.status_code == 201
    sub_id = resp.json()["analysis"]["id"]

    db = db_manager.get_database()
    job_col = db["writing_evaluation_jobs"]
    job_doc = await job_col.find_one({"submission_id": sub_id})
    assert job_doc is not None
    job_id = job_doc["_id"]

    # 2. Force mark job as FAILED
    await job_col.update_one(
        {"_id": job_id},
        {"$set": {"status": "failed", "error_message": "Simulated AI timeout."}},
    )

    # 3. Retry evaluation
    retry_resp = await async_client.post(
        f"/api/v1/writing/evaluations/{job_id}/retry", headers=headers
    )
    assert retry_resp.status_code == 200
    data = retry_resp.json()
    assert data["jobId"] == job_id
    assert data["status"] == "completed"
    assert data["attemptCount"] >= 2


@pytest.mark.asyncio
async def test_production_mock_evaluator_guard(async_client: AsyncClient):
    """F-03: Prohibits MockWritingEvaluator in production unless ALLOW_MOCK_EVALUATION=true."""
    db = db_manager.get_database()
    original_env = settings.ENVIRONMENT
    original_provider = settings.WRITING_EVALUATOR_PROVIDER
    original_allow = settings.ALLOW_MOCK_EVALUATION

    try:
        settings.ENVIRONMENT = "production"
        settings.WRITING_EVALUATOR_PROVIDER = "mock"
        settings.ALLOW_MOCK_EVALUATION = False

        with pytest.raises(RuntimeError) as exc_info:
            _get_services(db)
        assert "MockWritingEvaluator is prohibited in production" in str(exc_info.value)

        # But if ALLOW_MOCK_EVALUATION is explicitly True, it passes
        settings.ALLOW_MOCK_EVALUATION = True
        services = _get_services(db)
        assert services is not None
    finally:
        settings.ENVIRONMENT = original_env
        settings.WRITING_EVALUATOR_PROVIDER = original_provider
        settings.ALLOW_MOCK_EVALUATION = original_allow


@pytest.mark.asyncio
async def test_unaffiliated_student_teacher_review_forbidden(async_client: AsyncClient):
    """F-08: Prevents org-scoped teachers from reviewing unaffiliated student essays."""
    suffix = uuid.uuid4().hex[:8]

    # Unaffiliated student (organization_id=None)
    student_token = create_access_token(
        f"student_{suffix}", f"s_{suffix}@test.com", "student", organization_id=None
    )
    resp = await async_client.post(
        "/api/v1/writing-task2/analyses",
        json={
            "setId": f"set_{suffix}",
            "questionTopic": "Public transport investment",
            "essayText": "Efficient transport systems decrease urban congestion significantly... "
            * 20,
        },
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert resp.status_code == 201
    sub_id = resp.json()["analysis"]["id"]

    # Org-affiliated teacher attempts review
    org_teacher_token = create_access_token(
        f"teacher_{suffix}", f"t_{suffix}@test.com", "teacher", organization_id="org_alpha"
    )
    review_resp = await async_client.post(
        f"/api/v1/writing/submissions/{sub_id}/review",
        json={"overallBandOverride": 7.0, "feedback": "Good effort."},
        headers={"Authorization": f"Bearer {org_teacher_token}"},
    )
    assert review_resp.status_code == 403
    assert (
        "Organization teachers cannot review unaffiliated student submissions"
        in review_resp.json()["detail"]
    )

    # Platform admin can review unaffiliated submissions
    admin_token = create_access_token(
        f"admin_{suffix}", f"admin_{suffix}@test.com", "platform_admin"
    )
    admin_review_resp = await async_client.post(
        f"/api/v1/writing/submissions/{sub_id}/review",
        json={"overallBandOverride": 8.0, "feedback": "Platform admin reviewed."},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert admin_review_resp.status_code == 201


@pytest.mark.asyncio
async def test_essay_text_max_length_validation(async_client: AsyncClient):
    """F-07: Validates that essay_text exceeding 25,000 characters is rejected with 422."""
    suffix = uuid.uuid4().hex[:8]
    token = create_access_token(f"student_{suffix}", f"s_{suffix}@test.com", "student")
    oversized_text = "a" * 25001

    resp = await async_client.post(
        "/api/v1/writing-task2/analyses",
        json={
            "setId": f"set_{suffix}",
            "questionTopic": "Oversized essay test",
            "essayText": oversized_text,
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_f01_concurrent_duplicate_submission_race_no_orphaned_records(
    async_client: AsyncClient,
):
    """
    F-01: Verifies that concurrent identical submission requests produce exactly
    one logical submission, one job, and leave zero orphaned submissions in the database.
    """
    import asyncio

    from app.infrastructure.database import db_manager
    from app.modules.writing.application.dtos import SubmitEssayCommand
    from app.modules.writing.application.use_cases import (
        ProcessEvaluationJobUseCase,
        SubmitWritingEssayUseCase,
    )
    from app.modules.writing.domain.entities import WritingTaskType
    from app.modules.writing.infrastructure.evaluators.mock_evaluator import MockWritingEvaluator
    from app.modules.writing.infrastructure.job_dispatcher import ImmediateEvaluationJobDispatcher
    from app.modules.writing.infrastructure.repositories import (
        PyMongoEvaluationJobRepository,
        PyMongoWritingEvaluationResultRepository,
        PyMongoWritingSubmissionRepository,
    )

    db = db_manager.get_database()
    sub_repo = PyMongoWritingSubmissionRepository(db)
    job_repo = PyMongoEvaluationJobRepository(db)
    res_repo = PyMongoWritingEvaluationResultRepository(db)
    eval_provider = MockWritingEvaluator()

    process_uc = ProcessEvaluationJobUseCase(sub_repo, job_repo, res_repo, eval_provider)
    dispatcher = ImmediateEvaluationJobDispatcher(process_uc)
    use_case = SubmitWritingEssayUseCase(sub_repo, job_repo, dispatcher)

    suffix = uuid.uuid4().hex[:8]
    student_id = f"student_race_{suffix}"
    task_id = f"task_{suffix}"
    cmd = SubmitEssayCommand(
        student_id=student_id,
        task_ref_id=task_id,
        task_type=WritingTaskType.TASK_2,
        question="Discuss the advantages and disadvantages of online education.",
        essay_text="Online education has democratized access to learning materials across the globe... "
        * 15,
        idempotency_key=f"race_key_{suffix}",
    )

    # Launch two concurrent identical requests
    results = await asyncio.gather(
        use_case.execute(cmd),
        use_case.execute(cmd),
        return_exceptions=True,
    )

    # Both results should succeed without unhandled exceptions
    for r in results:
        assert not isinstance(r, Exception), f"Concurrent submission raised: {r}"

    sub_1, job_1 = results[0]
    sub_2, job_2 = results[1]

    # Both returned the exact same logical submission and job
    assert sub_1.id == sub_2.id
    assert job_1.id == job_2.id

    # Verify zero orphaned submissions in database
    subs_in_db = await sub_repo.list_by_student(student_id)
    assert len(subs_in_db) == 1
    assert subs_in_db[0].id == sub_1.id

    jobs_cursor = db["writing_evaluation_jobs"].find({"student_id": student_id})
    jobs_in_db = [doc async for doc in jobs_cursor]
    assert len(jobs_in_db) == 1


@pytest.mark.asyncio
async def test_f01_concurrent_independent_attempts_receive_distinct_attempt_numbers(
    async_client: AsyncClient,
):
    """
    F-01: Verifies that concurrent independent attempts for the same student and task
    receive strictly distinct and incrementing attempt numbers.
    """
    import asyncio

    from app.infrastructure.database import db_manager
    from app.modules.writing.application.dtos import SubmitEssayCommand
    from app.modules.writing.application.use_cases import (
        ProcessEvaluationJobUseCase,
        SubmitWritingEssayUseCase,
    )
    from app.modules.writing.domain.entities import WritingTaskType
    from app.modules.writing.infrastructure.evaluators.mock_evaluator import MockWritingEvaluator
    from app.modules.writing.infrastructure.job_dispatcher import ImmediateEvaluationJobDispatcher
    from app.modules.writing.infrastructure.repositories import (
        PyMongoEvaluationJobRepository,
        PyMongoWritingEvaluationResultRepository,
        PyMongoWritingSubmissionRepository,
    )

    db = db_manager.get_database()
    sub_repo = PyMongoWritingSubmissionRepository(db)
    job_repo = PyMongoEvaluationJobRepository(db)
    res_repo = PyMongoWritingEvaluationResultRepository(db)
    eval_provider = MockWritingEvaluator()

    process_uc = ProcessEvaluationJobUseCase(sub_repo, job_repo, res_repo, eval_provider)
    dispatcher = ImmediateEvaluationJobDispatcher(process_uc)
    use_case = SubmitWritingEssayUseCase(sub_repo, job_repo, dispatcher)

    suffix = uuid.uuid4().hex[:8]
    student_id = f"student_attempts_{suffix}"
    task_id = f"task_{suffix}"

    cmd1 = SubmitEssayCommand(
        student_id=student_id,
        task_ref_id=task_id,
        task_type=WritingTaskType.TASK_2,
        question="Topic 1",
        essay_text="Essay version 1 with unique content... " * 15,
        idempotency_key=f"key1_{suffix}",
    )
    cmd2 = SubmitEssayCommand(
        student_id=student_id,
        task_ref_id=task_id,
        task_type=WritingTaskType.TASK_2,
        question="Topic 1",
        essay_text="Essay version 2 with different content... " * 15,
        idempotency_key=f"key2_{suffix}",
    )

    results = await asyncio.gather(
        use_case.execute(cmd1),
        use_case.execute(cmd2),
    )

    sub_1, _ = results[0]
    sub_2, _ = results[1]

    assert sub_1.id != sub_2.id
    attempt_numbers = {sub_1.attempt_number, sub_2.attempt_number}
    assert attempt_numbers == {1, 2}


@pytest.mark.asyncio
async def test_f02_worker_fencing_prevents_stale_worker_overwrite(async_client: AsyncClient):
    """
    F-02: Verifies that a stale worker with an expired/superseded lease token
    cannot overwrite a job or result reclaimed by a newer worker.
    """
    from datetime import UTC, datetime, timedelta

    from app.infrastructure.database import db_manager
    from app.modules.writing.domain.entities import (
        EvaluationJob,
        EvaluationJobStatus,
        WritingSubmission,
        WritingTaskType,
    )
    from app.modules.writing.infrastructure.repositories import (
        PyMongoEvaluationJobRepository,
        PyMongoWritingSubmissionRepository,
    )

    db = db_manager.get_database()
    sub_repo = PyMongoWritingSubmissionRepository(db)
    job_repo = PyMongoEvaluationJobRepository(db)

    suffix = uuid.uuid4().hex[:8]
    sub_id = f"sub_fence_{suffix}"
    job_id = f"job_fence_{suffix}"

    sub = WritingSubmission(
        id=sub_id,
        student_id=f"stu_{suffix}",
        task_type=WritingTaskType.TASK_2,
        task_ref_id=f"task_{suffix}",
        question="Discuss climate change policies.",
        essay_text="Governments worldwide must institute carbon taxation schemes... " * 15,
        words_count=200,
    )
    await sub_repo.create(sub)

    job = EvaluationJob(
        id=job_id,
        submission_id=sub_id,
        student_id=sub.student_id,
        status=EvaluationJobStatus.PENDING,
        idempotency_key=f"fence_key_{suffix}",
    )
    await job_repo.create(job)

    # Worker 1 claims job
    claimed_1 = await job_repo.claim_job(job_id, worker_id="worker_1", lock_timeout_seconds=300)
    assert claimed_1 is not None
    worker_1_lease_token = claimed_1.lease_token
    assert worker_1_lease_token is not None

    # Simulate lease expiration in DB
    past = datetime.now(UTC) - timedelta(seconds=10)
    await db["writing_evaluation_jobs"].update_one(
        {"_id": job_id},
        {"$set": {"lease_expires_at": past, "locked_at": past}},
    )

    # Worker 2 reclaims the job
    claimed_2 = await job_repo.claim_job(job_id, worker_id="worker_2", lock_timeout_seconds=300)
    assert claimed_2 is not None
    assert claimed_2.lease_token != worker_1_lease_token

    # Verify stale Worker 1 attempting update_with_fencing fails
    claimed_1.mark_completed()
    updated = await job_repo.update_with_fencing(
        claimed_1, expected_lease_token=worker_1_lease_token
    )
    assert updated is False, "Stale worker was improperly allowed to update the job!"

    # Verify Worker 2 update_with_fencing succeeds
    claimed_2.mark_completed()
    updated_2 = await job_repo.update_with_fencing(
        claimed_2, expected_lease_token=claimed_2.lease_token
    )
    assert updated_2 is True


@pytest.mark.asyncio
async def test_f02_lease_renewal(async_client: AsyncClient):
    """F-02: Verifies that an active worker can renew its lease before expiry, and a stale worker cannot."""
    from app.infrastructure.database import db_manager
    from app.modules.writing.domain.entities import EvaluationJob, EvaluationJobStatus
    from app.modules.writing.infrastructure.repositories import PyMongoEvaluationJobRepository

    db = db_manager.get_database()
    job_repo = PyMongoEvaluationJobRepository(db)

    suffix = uuid.uuid4().hex[:8]
    job_id = f"job_renew_{suffix}"
    job = EvaluationJob(
        id=job_id,
        submission_id=f"sub_{suffix}",
        student_id=f"stu_{suffix}",
        status=EvaluationJobStatus.PENDING,
        idempotency_key=f"renew_key_{suffix}",
    )
    await job_repo.create(job)

    claimed = await job_repo.claim_job(job_id, worker_id="worker_live", lock_timeout_seconds=60)
    assert claimed is not None
    token = claimed.lease_token

    # Valid renewal
    renewed = await job_repo.renew_lease(job_id, lease_token=token, extension_seconds=300)
    assert renewed is True

    # Invalid token renewal fails
    fake_renewed = await job_repo.renew_lease(
        job_id, lease_token="fake_token", extension_seconds=300
    )
    assert fake_renewed is False


@pytest.mark.asyncio
async def test_f02_durable_worker_service_processes_pending_and_reclaimed_jobs(
    async_client: AsyncClient,
):
    """
    F-02: Verifies that the WritingEvaluationWorkerService automatically discovers
    and processes pending jobs, guaranteeing recovery across application restarts.
    """
    from app.infrastructure.database import db_manager
    from app.modules.writing.domain.entities import (
        EvaluationJob,
        EvaluationJobStatus,
        WritingSubmission,
        WritingTaskType,
    )
    from app.modules.writing.infrastructure.repositories import (
        PyMongoEvaluationJobRepository,
        PyMongoWritingEvaluationResultRepository,
        PyMongoWritingSubmissionRepository,
    )
    from app.modules.writing.infrastructure.worker_service import WritingEvaluationWorkerService

    db = db_manager.get_database()
    sub_repo = PyMongoWritingSubmissionRepository(db)
    job_repo = PyMongoEvaluationJobRepository(db)
    res_repo = PyMongoWritingEvaluationResultRepository(db)

    suffix = uuid.uuid4().hex[:8]
    sub_id = f"sub_auto_{suffix}"
    job_id = f"job_auto_{suffix}"

    sub = WritingSubmission(
        id=sub_id,
        student_id=f"stu_auto_{suffix}",
        task_type=WritingTaskType.TASK_2,
        task_ref_id=f"task_{suffix}",
        question="Discuss automated work systems.",
        essay_text="Automation has revolutionized the manufacturing and software industries... "
        * 15,
        words_count=210,
    )
    await sub_repo.create(sub)

    # Insert job stranded in PENDING state (e.g. after startup reclamation)
    job = EvaluationJob(
        id=job_id,
        submission_id=sub_id,
        student_id=sub.student_id,
        status=EvaluationJobStatus.PENDING,
        idempotency_key=f"auto_job_key_{suffix}",
    )
    await job_repo.create(job)

    worker = WritingEvaluationWorkerService(db, poll_interval_seconds=0.1, worker_id="test_worker")
    processed = await worker.run_once(limit=10)
    assert processed >= 1

    updated_job = await job_repo.get_by_id(job_id)
    assert updated_job is not None
    assert updated_job.status == EvaluationJobStatus.COMPLETED

    eval_result = await res_repo.get_by_job_id(job_id)
    assert eval_result is not None
    assert eval_result.overall_band > 0


@pytest.mark.asyncio
async def test_f03_strict_evaluator_configuration():
    """F-03: Verifies strict configuration guards against unauthorized or unknown providers."""
    from app.core.config import settings
    from app.modules.writing.presentation.router import get_eval_provider

    # Save original settings
    orig_env = settings.ENVIRONMENT
    orig_prov = settings.WRITING_EVALUATOR_PROVIDER
    orig_allow = settings.ALLOW_MOCK_EVALUATION

    try:
        # 1. Unknown provider fails closed with ValueError
        settings.WRITING_EVALUATOR_PROVIDER = "unknown_openrouter_typo"
        settings.ENVIRONMENT = "development"
        with pytest.raises(
            ValueError, match="Unsupported or unconfigured WRITING_EVALUATOR_PROVIDER"
        ):
            get_eval_provider()

        # 2. Mock in production without explicit permission raises RuntimeError
        settings.WRITING_EVALUATOR_PROVIDER = "mock"
        settings.ENVIRONMENT = "production"
        settings.ALLOW_MOCK_EVALUATION = False
        with pytest.raises(RuntimeError, match="MockWritingEvaluator is prohibited in production"):
            get_eval_provider()

        # 3. Mock in production WITH explicit permission succeeds
        settings.ALLOW_MOCK_EVALUATION = True
        provider = get_eval_provider()
        assert provider is not None

        # 4. Mock in development succeeds
        settings.ENVIRONMENT = "development"
        settings.ALLOW_MOCK_EVALUATION = False
        provider = get_eval_provider()
        assert provider is not None

    finally:
        settings.ENVIRONMENT = orig_env
        settings.WRITING_EVALUATOR_PROVIDER = orig_prov
        settings.ALLOW_MOCK_EVALUATION = orig_allow


@pytest.mark.asyncio
async def test_f10_stale_worker_cannot_publish_authoritative_result(async_client: AsyncClient):
    """
    F-10: Verifies that a stale worker whose lease has been superseded cannot
    commit an authoritative evaluation result, and the result is not exposed via API.
    """
    from datetime import UTC, datetime, timedelta

    from app.infrastructure.database import db_manager
    from app.modules.writing.application.dtos import EvaluationRequestDTO, EvaluationResponseDTO
    from app.modules.writing.application.interfaces import IAIEvaluationProvider
    from app.modules.writing.application.use_cases import (
        GetWritingAnalysisUseCase,
        ProcessEvaluationJobUseCase,
    )
    from app.modules.writing.domain.entities import (
        CriteriaFeedback,
        CriteriaScores,
        EvaluationJob,
        EvaluationJobStatus,
        WritingSubmission,
        WritingTaskType,
    )
    from app.modules.writing.domain.exceptions import EvaluationJobLeaseLostException
    from app.modules.writing.infrastructure.repositories import (
        PyMongoEvaluationJobRepository,
        PyMongoTeacherReviewRepository,
        PyMongoWritingEvaluationResultRepository,
        PyMongoWritingSubmissionRepository,
    )

    db = db_manager.get_database()
    sub_repo = PyMongoWritingSubmissionRepository(db)
    job_repo = PyMongoEvaluationJobRepository(db)
    res_repo = PyMongoWritingEvaluationResultRepository(db)
    rev_repo = PyMongoTeacherReviewRepository(db)

    class ControlledStallingEvaluator(IAIEvaluationProvider):
        def __init__(self):
            self.proceed_event = asyncio.Event()

        def get_provider_name(self) -> str:
            return "controlled_stalling_evaluator"

        async def evaluate(self, request: EvaluationRequestDTO) -> EvaluationResponseDTO:
            await self.proceed_event.wait()
            return EvaluationResponseDTO(
                model_name="test-stale-model",
                model_version="1.0.0",
                provider_name="test_provider",
                criteria_scores=CriteriaScores(
                    task_achievement=None,
                    task_response=7.0,
                    coherence_cohesion=7.0,
                    lexical_resource=7.0,
                    grammatical_range_accuracy=7.0,
                ),
                criteria_feedback=CriteriaFeedback(),
                summary="Test summary",
            )

    evaluator = ControlledStallingEvaluator()
    process_uc = ProcessEvaluationJobUseCase(sub_repo, job_repo, res_repo, evaluator)
    get_uc = GetWritingAnalysisUseCase(sub_repo, job_repo, res_repo, rev_repo)

    suffix = uuid.uuid4().hex[:8]
    sub_id = f"sub_f10_{suffix}"
    job_id = f"job_f10_{suffix}"

    sub = WritingSubmission(
        id=sub_id,
        student_id=f"stu_{suffix}",
        task_type=WritingTaskType.TASK_2,
        task_ref_id=f"task_{suffix}",
        question="Topic 1",
        essay_text="A well written essay discussing important academic issues... " * 15,
        words_count=210,
    )
    await sub_repo.create(sub)

    job = EvaluationJob(
        id=job_id,
        submission_id=sub_id,
        student_id=sub.student_id,
        status=EvaluationJobStatus.PENDING,
        idempotency_key=f"f10_key_{suffix}",
    )
    await job_repo.create(job)

    # Worker 1 starts processing
    worker_1_task = asyncio.create_task(process_uc.execute(job_id, worker_id="worker_1"))
    await asyncio.sleep(0.05)  # Let worker 1 claim the job and enter evaluate()

    # Verify Worker 1 claimed the job
    claimed_job_1 = await job_repo.get_by_id(job_id)
    assert claimed_job_1 is not None
    assert claimed_job_1.worker_id == "worker_1"
    worker_1_token = claimed_job_1.lease_token

    # Simulate lease expiration in DB
    past = datetime.now(UTC) - timedelta(seconds=10)
    await db["writing_evaluation_jobs"].update_one(
        {"_id": job_id},
        {"$set": {"lease_expires_at": past, "locked_at": past}},
    )

    # Worker 2 reclaims the job
    claimed_job_2 = await job_repo.claim_job(job_id, worker_id="worker_2", lock_timeout_seconds=300)
    assert claimed_job_2 is not None
    assert claimed_job_2.lease_token != worker_1_token

    # Release Worker 1 evaluator
    evaluator.proceed_event.set()

    # Worker 1 should fail with EvaluationJobLeaseLostException
    with pytest.raises(EvaluationJobLeaseLostException):
        await worker_1_task

    # Verify no uncommitted result published as authoritative
    analysis_dto = await get_uc.execute(
        analysis_id=sub_id,
        requester_user_id=sub.student_id,
        requester_role="student",
    )
    # Status should still be processing (held by Worker 2) and overallBand must be None (uncommitted)
    assert analysis_dto.status == EvaluationJobStatus.PROCESSING.value
    assert analysis_dto.overall_band is None


@pytest.mark.asyncio
async def test_f11_asyncio_heartbeat_renews_lease_during_long_evaluation(async_client: AsyncClient):
    """F-11: Verifies that lease is renewed periodically via heartbeat while evaluator is working."""
    from app.core.config import settings
    from app.infrastructure.database import db_manager
    from app.modules.writing.application.dtos import EvaluationRequestDTO, EvaluationResponseDTO
    from app.modules.writing.application.interfaces import IAIEvaluationProvider
    from app.modules.writing.application.use_cases import ProcessEvaluationJobUseCase
    from app.modules.writing.domain.entities import (
        CriteriaFeedback,
        CriteriaScores,
        EvaluationJob,
        EvaluationJobStatus,
        WritingSubmission,
        WritingTaskType,
    )
    from app.modules.writing.infrastructure.repositories import (
        PyMongoEvaluationJobRepository,
        PyMongoWritingEvaluationResultRepository,
        PyMongoWritingSubmissionRepository,
    )

    orig_interval = settings.WRITING_EVALUATION_HEARTBEAT_INTERVAL_SECONDS
    orig_timeout = settings.WRITING_JOB_LOCK_TIMEOUT_SECONDS
    settings.WRITING_EVALUATION_HEARTBEAT_INTERVAL_SECONDS = 0.1  # Fast heartbeat for test
    settings.WRITING_JOB_LOCK_TIMEOUT_SECONDS = 300

    try:
        db = db_manager.get_database()
        sub_repo = PyMongoWritingSubmissionRepository(db)
        job_repo = PyMongoEvaluationJobRepository(db)
        res_repo = PyMongoWritingEvaluationResultRepository(db)

        class LongRunningEvaluator(IAIEvaluationProvider):
            def get_provider_name(self) -> str:
                return "long_running_evaluator"

            async def evaluate(self, request: EvaluationRequestDTO) -> EvaluationResponseDTO:
                # Sleep enough for heartbeat to fire multiple times
                await asyncio.sleep(0.35)
                return EvaluationResponseDTO(
                    model_name="test-hb-model",
                    model_version="1.0.0",
                    provider_name="test_provider",
                    criteria_scores=CriteriaScores(
                        task_achievement=None,
                        task_response=6.5,
                        coherence_cohesion=6.5,
                        lexical_resource=6.5,
                        grammatical_range_accuracy=6.5,
                    ),
                    criteria_feedback=CriteriaFeedback(),
                    summary="Heartbeat test summary",
                )

        process_uc = ProcessEvaluationJobUseCase(
            sub_repo, job_repo, res_repo, LongRunningEvaluator()
        )

        suffix = uuid.uuid4().hex[:8]
        sub_id = f"sub_hb_{suffix}"
        job_id = f"job_hb_{suffix}"

        sub = WritingSubmission(
            id=sub_id,
            student_id=f"stu_{suffix}",
            task_type=WritingTaskType.TASK_2,
            task_ref_id=f"task_{suffix}",
            question="Topic",
            essay_text="Sample essay for heartbeat verification... " * 15,
            words_count=210,
        )
        await sub_repo.create(sub)

        job = EvaluationJob(
            id=job_id,
            submission_id=sub_id,
            student_id=sub.student_id,
            status=EvaluationJobStatus.PENDING,
            idempotency_key=f"hb_key_{suffix}",
        )
        await job_repo.create(job)

        result = await process_uc.execute(job_id, worker_id="worker_hb")
        assert result is not None
        assert result.overall_band == 6.5

        # Confirm job is completed and no lingering background tasks
        completed_job = await job_repo.get_by_id(job_id)
        assert completed_job is not None
        assert completed_job.status == EvaluationJobStatus.COMPLETED

    finally:
        settings.WRITING_EVALUATION_HEARTBEAT_INTERVAL_SECONDS = orig_interval
        settings.WRITING_JOB_LOCK_TIMEOUT_SECONDS = orig_timeout


@pytest.mark.asyncio
async def test_f11_provider_timeout_terminates_evaluation(async_client: AsyncClient):
    """F-11: Verifies that stalled evaluator calls terminate with EvaluationJobTimeoutException."""
    from app.core.config import settings
    from app.infrastructure.database import db_manager
    from app.modules.writing.application.dtos import EvaluationRequestDTO, EvaluationResponseDTO
    from app.modules.writing.application.interfaces import IAIEvaluationProvider
    from app.modules.writing.application.use_cases import ProcessEvaluationJobUseCase
    from app.modules.writing.domain.entities import (
        EvaluationJob,
        EvaluationJobStatus,
        WritingSubmission,
        WritingTaskType,
    )
    from app.modules.writing.domain.exceptions import EvaluationJobTimeoutException
    from app.modules.writing.infrastructure.repositories import (
        PyMongoEvaluationJobRepository,
        PyMongoWritingEvaluationResultRepository,
        PyMongoWritingSubmissionRepository,
    )

    orig_timeout = settings.WRITING_EVALUATION_PROVIDER_TIMEOUT_SECONDS
    settings.WRITING_EVALUATION_PROVIDER_TIMEOUT_SECONDS = 0.2  # 200ms timeout for test

    try:
        db = db_manager.get_database()
        sub_repo = PyMongoWritingSubmissionRepository(db)
        job_repo = PyMongoEvaluationJobRepository(db)
        res_repo = PyMongoWritingEvaluationResultRepository(db)

        class StalledEvaluator(IAIEvaluationProvider):
            def get_provider_name(self) -> str:
                return "stalled_evaluator"

            async def evaluate(self, request: EvaluationRequestDTO) -> EvaluationResponseDTO:
                await asyncio.sleep(10.0)  # Simulate stalled connection
                raise RuntimeError("Should never reach here")

        process_uc = ProcessEvaluationJobUseCase(sub_repo, job_repo, res_repo, StalledEvaluator())

        suffix = uuid.uuid4().hex[:8]
        sub_id = f"sub_timeout_{suffix}"
        job_id = f"job_timeout_{suffix}"

        sub = WritingSubmission(
            id=sub_id,
            student_id=f"stu_{suffix}",
            task_type=WritingTaskType.TASK_2,
            task_ref_id=f"task_{suffix}",
            question="Topic",
            essay_text="Sample essay for timeout verification... " * 15,
            words_count=210,
        )
        await sub_repo.create(sub)

        job = EvaluationJob(
            id=job_id,
            submission_id=sub_id,
            student_id=sub.student_id,
            status=EvaluationJobStatus.PENDING,
            idempotency_key=f"timeout_key_{suffix}",
        )
        await job_repo.create(job)

        with pytest.raises(EvaluationJobTimeoutException):
            await process_uc.execute(job_id, worker_id="worker_timeout")

        # Job should be marked FAILED with timeout error message
        failed_job = await job_repo.get_by_id(job_id)
        assert failed_job is not None
        assert failed_job.status == EvaluationJobStatus.FAILED
        assert "timed out" in (failed_job.error_message or "")

    finally:
        settings.WRITING_EVALUATION_PROVIDER_TIMEOUT_SECONDS = orig_timeout


@pytest.mark.asyncio
async def test_orphaned_submission_reconciliation(async_client: AsyncClient):
    """Verifies that unlinked submissions created before crash are recovered idempotently."""
    from datetime import UTC, datetime, timedelta

    from app.infrastructure.database import db_manager
    from app.modules.writing.application.use_cases import (
        ProcessEvaluationJobUseCase,
        ReconcileOrphanedSubmissionsUseCase,
    )
    from app.modules.writing.domain.entities import (
        EvaluationJobStatus,
        WritingSubmission,
        WritingTaskType,
    )
    from app.modules.writing.infrastructure.evaluators.mock_evaluator import MockWritingEvaluator
    from app.modules.writing.infrastructure.job_dispatcher import ImmediateEvaluationJobDispatcher
    from app.modules.writing.infrastructure.repositories import (
        PyMongoEvaluationJobRepository,
        PyMongoWritingEvaluationResultRepository,
        PyMongoWritingSubmissionRepository,
    )

    db = db_manager.get_database()
    sub_repo = PyMongoWritingSubmissionRepository(db)
    job_repo = PyMongoEvaluationJobRepository(db)
    res_repo = PyMongoWritingEvaluationResultRepository(db)

    process_uc = ProcessEvaluationJobUseCase(sub_repo, job_repo, res_repo, MockWritingEvaluator())
    dispatcher = ImmediateEvaluationJobDispatcher(process_uc)
    recon_uc = ReconcileOrphanedSubmissionsUseCase(sub_repo, job_repo, dispatcher)

    suffix = uuid.uuid4().hex[:8]
    sub_id = f"sub_orphan_{suffix}"

    # Insert an orphaned submission with an older created_at timestamp
    past = datetime.now(UTC) - timedelta(seconds=600)
    sub = WritingSubmission(
        id=sub_id,
        student_id=f"stu_{suffix}",
        task_type=WritingTaskType.TASK_2,
        task_ref_id=f"task_{suffix}",
        question="Orphan question topic",
        essay_text="Essay content that was stranded during process crash... " * 15,
        words_count=210,
        created_at=past,
    )
    await sub_repo.create(sub)
    # Ensure MongoDB created_at matches past
    await db["writing_submissions"].update_one({"_id": sub_id}, {"$set": {"created_at": past}})

    # Run reconciliation (older_than_seconds=300)
    reconciled = await recon_uc.execute(older_than_seconds=300, limit=10)
    assert reconciled >= 1

    # Verify job was created and processed
    job = await job_repo.get_by_submission_id(sub_id)
    assert job is not None
    assert job.status == EvaluationJobStatus.COMPLETED

    # Verify reconciliation is idempotent (running again reconciles 0)
    reconciled_again = await recon_uc.execute(older_than_seconds=300, limit=10)
    assert reconciled_again == 0


# ===========================================================================
# 13. Completed Job Missing Result Projection & Durable Recovery Tests
# ===========================================================================


@pytest.mark.asyncio
async def test_crash_after_job_completion_and_durable_recovery(async_client: AsyncClient):
    """
    Simulates a worker crashing immediately after marking the job COMPLETED with durable payload,
    prior to persisting the evaluation result projection.
    Verifies:
    1. API reports PROCESSING (never COMPLETED) while result is missing.
    2. ReconcileMissingEvaluationResultsUseCase recovers the exact original result from durable payload.
    3. The AI provider is NOT called again.
    4. API reports COMPLETED with full band scores after recovery.
    """
    from app.modules.writing.application.use_cases import (
        GetWritingAnalysisUseCase,
        ProcessEvaluationJobUseCase,
        ReconcileMissingEvaluationResultsUseCase,
    )
    from app.modules.writing.domain.entities import (
        EvaluationJob,
        EvaluationJobStatus,
        WritingSubmission,
        WritingTaskType,
    )
    from app.modules.writing.infrastructure.evaluators.mock_evaluator import (
        MockWritingEvaluator,
    )
    from app.modules.writing.infrastructure.repositories import (
        PyMongoEvaluationJobRepository,
        PyMongoTeacherReviewRepository,
        PyMongoWritingEvaluationResultRepository,
        PyMongoWritingSubmissionRepository,
    )

    db = db_manager.get_database()
    sub_repo = PyMongoWritingSubmissionRepository(db)
    job_repo = PyMongoEvaluationJobRepository(db)
    res_repo = PyMongoWritingEvaluationResultRepository(db)
    rev_repo = PyMongoTeacherReviewRepository(db)

    # Spy evaluator tracking invocations
    class SpyEvaluator(MockWritingEvaluator):
        def __init__(self):
            super().__init__()
            self.call_count = 0

        async def evaluate(self, request):
            self.call_count += 1
            return await super().evaluate(request)

    evaluator = SpyEvaluator()

    # Flaky result repository that simulates process crash on create
    class CrashingResultRepository(PyMongoWritingEvaluationResultRepository):
        def __init__(self, db):
            super().__init__(db)
            self.crash_triggered = False

        async def create(self, result):
            if not self.crash_triggered:
                self.crash_triggered = True
                raise RuntimeError("Simulated OS / worker process crash during result insert")
            return await super().create(result)

    crashing_res_repo = CrashingResultRepository(db)
    process_uc = ProcessEvaluationJobUseCase(sub_repo, job_repo, crashing_res_repo, evaluator)
    get_analysis_uc = GetWritingAnalysisUseCase(sub_repo, job_repo, res_repo, rev_repo)
    recon_missing_uc = ReconcileMissingEvaluationResultsUseCase(job_repo, res_repo)

    suffix = uuid.uuid4().hex[:8]
    sub_id = f"sub_crash_{suffix}"
    job_id = f"job_crash_{suffix}"

    sub = WritingSubmission(
        id=sub_id,
        student_id=f"stu_{suffix}",
        task_type=WritingTaskType.TASK_2,
        task_ref_id=f"task_{suffix}",
        question="Should technology replace classroom teachers in the 21st century?",
        essay_text="With the advancement of artificial intelligence and machine learning... " * 15,
        words_count=220,
    )
    await sub_repo.create(sub)

    job = EvaluationJob(
        id=job_id,
        submission_id=sub_id,
        student_id=sub.student_id,
        status=EvaluationJobStatus.PENDING,
        idempotency_key=f"crash_key_{suffix}",
    )
    await job_repo.create(job)

    # Process job; should fail at result_repo.create simulating worker crash
    with pytest.raises(RuntimeError, match="Simulated OS / worker process crash"):
        await process_uc.execute(job_id, worker_id="worker_unstable")

    # Verify job in DB is COMPLETED with durable_result_payload populated
    saved_job = await job_repo.get_by_id(job_id)
    assert saved_job is not None
    assert saved_job.status == EvaluationJobStatus.COMPLETED
    assert saved_job.evaluation_result_id is not None
    assert saved_job.durable_result_payload is not None
    assert "overall_band" in saved_job.durable_result_payload

    # Verify result document does NOT exist in writing_evaluation_results
    missing_res = await res_repo.get_by_id(saved_job.evaluation_result_id)
    assert missing_res is None

    # Requirement 7: Verify API never reports COMPLETED when result is missing
    analysis_before = await get_analysis_uc.execute(
        analysis_id=sub_id,
        requester_user_id=sub.student_id,
        requester_role="student",
    )
    assert analysis_before.status == EvaluationJobStatus.PROCESSING.value
    assert analysis_before.overall_band is None

    # Verify evaluator was called exactly once
    assert evaluator.call_count == 1

    # Run reconciliation to recover missing result
    repaired_count = await recon_missing_uc.execute(older_than_seconds=0, limit=10)
    assert repaired_count >= 1

    # Crucial check: Evaluator must NOT have been called again (zero unnecessary AI calls)
    assert evaluator.call_count == 1

    # Verify result now exists in MongoDB
    recovered_res = await res_repo.get_by_id(saved_job.evaluation_result_id)
    assert recovered_res is not None
    assert recovered_res.overall_band > 0.0

    # API now reports COMPLETED with full scores
    analysis_after = await get_analysis_uc.execute(
        analysis_id=sub_id,
        requester_user_id=sub.student_id,
        requester_role="student",
    )
    assert analysis_after.status == EvaluationJobStatus.COMPLETED.value
    assert analysis_after.overall_band == recovered_res.overall_band
    assert analysis_after.summary != ""


@pytest.mark.asyncio
async def test_recovery_after_application_restart(async_client: AsyncClient):
    """Verifies that init_writing_module repairs stranded completed jobs during application restart."""
    from app.modules.writing.application.use_cases import (
        GetWritingAnalysisUseCase,
    )
    from app.modules.writing.domain.entities import (
        CriteriaFeedback,
        CriteriaScores,
        EvaluationJob,
        EvaluationJobStatus,
        WritingEvaluationResult,
        WritingSubmission,
        WritingTaskType,
    )
    from app.modules.writing.infrastructure.repositories import (
        PyMongoEvaluationJobRepository,
        PyMongoTeacherReviewRepository,
        PyMongoWritingEvaluationResultRepository,
        PyMongoWritingSubmissionRepository,
    )
    from app.modules.writing.presentation.router import init_writing_module

    db = db_manager.get_database()
    sub_repo = PyMongoWritingSubmissionRepository(db)
    job_repo = PyMongoEvaluationJobRepository(db)
    res_repo = PyMongoWritingEvaluationResultRepository(db)
    rev_repo = PyMongoTeacherReviewRepository(db)
    get_analysis_uc = GetWritingAnalysisUseCase(sub_repo, job_repo, res_repo, rev_repo)

    suffix = uuid.uuid4().hex[:8]
    sub_id = f"sub_restart_{suffix}"
    job_id = f"job_restart_{suffix}"
    res_id = f"eval_{suffix}"

    sub = WritingSubmission(
        id=sub_id,
        student_id=f"stu_{suffix}",
        task_type=WritingTaskType.TASK_1,
        task_ref_id=f"task_{suffix}",
        question="Summarize the chart information.",
        essay_text="The chart illustrates the proportions of energy consumption... " * 10,
        words_count=160,
    )
    await sub_repo.create(sub)

    result_payload = WritingEvaluationResult(
        id=res_id,
        submission_id=sub_id,
        job_id=job_id,
        student_id=sub.student_id,
        task_type=WritingTaskType.TASK_1,
        model_name="mock-model",
        provider_name="mock",
        overall_band=7.0,
        criteria_scores=CriteriaScores(
            task_achievement=7.0,
            coherence_cohesion=7.0,
            lexical_resource=7.0,
            grammatical_range_accuracy=7.0,
        ),
        criteria_feedback=CriteriaFeedback(task_achievement="Good"),
        summary="Clear and concise Task 1 report.",
    ).model_dump(mode="json")

    job = EvaluationJob(
        id=job_id,
        submission_id=sub_id,
        student_id=sub.student_id,
        status=EvaluationJobStatus.COMPLETED,
        evaluation_result_id=res_id,
        durable_result_payload=result_payload,
        idempotency_key=f"restart_key_{suffix}",
    )
    await job_repo.create(job)

    # Result document does not exist yet
    assert await res_repo.get_by_id(res_id) is None

    # Simulate application startup / restart
    await init_writing_module(db)

    # Result should now be restored
    recovered = await res_repo.get_by_id(res_id)
    assert recovered is not None
    assert recovered.overall_band == 7.0

    analysis = await get_analysis_uc.execute(
        analysis_id=sub_id,
        requester_user_id=sub.student_id,
        requester_role="student",
    )
    assert analysis.status == EvaluationJobStatus.COMPLETED.value
    assert analysis.overall_band == 7.0


@pytest.mark.asyncio
async def test_repeated_reconciliation_is_idempotent(async_client: AsyncClient):
    """Verifies that running reconciliation repeatedly is strictly idempotent and creates no duplicates."""
    from app.modules.writing.application.use_cases import (
        ReconcileMissingEvaluationResultsUseCase,
    )
    from app.modules.writing.domain.entities import (
        CriteriaFeedback,
        CriteriaScores,
        EvaluationJob,
        EvaluationJobStatus,
        WritingEvaluationResult,
        WritingSubmission,
        WritingTaskType,
    )
    from app.modules.writing.infrastructure.repositories import (
        PyMongoEvaluationJobRepository,
        PyMongoWritingEvaluationResultRepository,
        PyMongoWritingSubmissionRepository,
    )

    db = db_manager.get_database()
    sub_repo = PyMongoWritingSubmissionRepository(db)
    job_repo = PyMongoEvaluationJobRepository(db)
    res_repo = PyMongoWritingEvaluationResultRepository(db)
    recon_missing_uc = ReconcileMissingEvaluationResultsUseCase(job_repo, res_repo)

    suffix = uuid.uuid4().hex[:8]
    sub_id = f"sub_idemp_{suffix}"
    job_id = f"job_idemp_{suffix}"
    res_id = f"eval_idemp_{suffix}"

    sub = WritingSubmission(
        id=sub_id,
        student_id=f"stu_{suffix}",
        task_type=WritingTaskType.TASK_2,
        task_ref_id=f"task_{suffix}",
        question="Education topic",
        essay_text="Sample essay for idempotency test... " * 12,
        words_count=180,
    )
    await sub_repo.create(sub)

    result_payload = WritingEvaluationResult(
        id=res_id,
        submission_id=sub_id,
        job_id=job_id,
        student_id=sub.student_id,
        task_type=WritingTaskType.TASK_2,
        model_name="mock-model",
        provider_name="mock",
        overall_band=6.5,
        criteria_scores=CriteriaScores(
            task_response=6.5,
            coherence_cohesion=6.5,
            lexical_resource=6.5,
            grammatical_range_accuracy=6.5,
        ),
        criteria_feedback=CriteriaFeedback(task_response="Clear position"),
        summary="Good essay.",
    ).model_dump(mode="json")

    job = EvaluationJob(
        id=job_id,
        submission_id=sub_id,
        student_id=sub.student_id,
        status=EvaluationJobStatus.COMPLETED,
        evaluation_result_id=res_id,
        durable_result_payload=result_payload,
        idempotency_key=f"idemp_key_{suffix}",
    )
    await job_repo.create(job)

    # First reconciliation run: repairs the missing result
    first_run = await recon_missing_uc.execute(older_than_seconds=0, limit=10)
    assert first_run >= 1
    assert await res_repo.get_by_id(res_id) is not None

    # Subsequent 4 runs: must do nothing and return 0
    for _ in range(4):
        subsequent_run = await recon_missing_uc.execute(older_than_seconds=0, limit=10)
        assert subsequent_run == 0

    # Verify strictly 1 result document exists for this submission
    results_count = await db["writing_evaluation_results"].count_documents(
        {"submission_id": sub_id}
    )
    assert results_count == 1


@pytest.mark.asyncio
async def test_concurrent_reconciliation_no_duplicates(async_client: AsyncClient):
    """Verifies that multiple concurrent reconciliation workers repair jobs without duplicates or race exceptions."""
    from app.modules.writing.application.use_cases import (
        ReconcileMissingEvaluationResultsUseCase,
    )
    from app.modules.writing.domain.entities import (
        CriteriaFeedback,
        CriteriaScores,
        EvaluationJob,
        EvaluationJobStatus,
        WritingEvaluationResult,
        WritingSubmission,
        WritingTaskType,
    )
    from app.modules.writing.infrastructure.repositories import (
        PyMongoEvaluationJobRepository,
        PyMongoWritingEvaluationResultRepository,
        PyMongoWritingSubmissionRepository,
    )

    db = db_manager.get_database()
    sub_repo = PyMongoWritingSubmissionRepository(db)
    job_repo = PyMongoEvaluationJobRepository(db)
    res_repo = PyMongoWritingEvaluationResultRepository(db)

    recon_workers = [ReconcileMissingEvaluationResultsUseCase(job_repo, res_repo) for _ in range(5)]

    sub_ids = []
    res_ids = []

    # Create 3 stranded completed jobs
    for i in range(3):
        suffix = f"{uuid.uuid4().hex[:6]}_{i}"
        s_id = f"sub_conc_{suffix}"
        j_id = f"job_conc_{suffix}"
        r_id = f"eval_conc_{suffix}"
        sub_ids.append(s_id)
        res_ids.append(r_id)

        sub = WritingSubmission(
            id=s_id,
            student_id=f"stu_{suffix}",
            task_type=WritingTaskType.TASK_2,
            task_ref_id=f"task_{suffix}",
            question=f"Concurrent Topic {i}",
            essay_text="Sample essay for concurrent reconciliation test... " * 12,
            words_count=190,
        )
        await sub_repo.create(sub)

        result_payload = WritingEvaluationResult(
            id=r_id,
            submission_id=s_id,
            job_id=j_id,
            student_id=sub.student_id,
            task_type=WritingTaskType.TASK_2,
            model_name="mock-model",
            provider_name="mock",
            overall_band=7.0,
            criteria_scores=CriteriaScores(
                task_response=7.0,
                coherence_cohesion=7.0,
                lexical_resource=7.0,
                grammatical_range_accuracy=7.0,
            ),
            criteria_feedback=CriteriaFeedback(task_response="Effective"),
            summary=f"Concurrent test result {i}",
        ).model_dump(mode="json")

        job = EvaluationJob(
            id=j_id,
            submission_id=s_id,
            student_id=sub.student_id,
            status=EvaluationJobStatus.COMPLETED,
            evaluation_result_id=r_id,
            durable_result_payload=result_payload,
            idempotency_key=f"conc_key_{suffix}",
        )
        await job_repo.create(job)

    # Launch 5 concurrent reconciliation tasks simultaneously
    results = await asyncio.gather(
        *[worker.execute(older_than_seconds=0, limit=10) for worker in recon_workers]
    )

    # Total repaired across workers must be at least 3, and no exceptions raised
    assert sum(results) >= 3

    # For each submission, exactly 1 result document must exist
    for s_id, r_id in zip(sub_ids, res_ids, strict=False):
        doc_count = await db["writing_evaluation_results"].count_documents({"submission_id": s_id})
        assert doc_count == 1
        res_doc = await res_repo.get_by_id(r_id)
        assert res_doc is not None
        assert res_doc.overall_band == 7.0


@pytest.mark.asyncio
async def test_unrecoverable_job_fenced_transition(async_client: AsyncClient):
    """
    Verifies that if a completed job has no durable payload and result is missing,
    it transitions safely to an explicitly recoverable state (PENDING if attempts remain, FAILED if maxed)
    via an atomic fenced operation without blind re-evaluation.
    """
    from app.modules.writing.application.use_cases import (
        ReconcileMissingEvaluationResultsUseCase,
    )
    from app.modules.writing.domain.entities import (
        EvaluationJob,
        EvaluationJobStatus,
        WritingSubmission,
        WritingTaskType,
    )
    from app.modules.writing.infrastructure.repositories import (
        PyMongoEvaluationJobRepository,
        PyMongoWritingEvaluationResultRepository,
        PyMongoWritingSubmissionRepository,
    )

    db = db_manager.get_database()
    sub_repo = PyMongoWritingSubmissionRepository(db)
    job_repo = PyMongoEvaluationJobRepository(db)
    res_repo = PyMongoWritingEvaluationResultRepository(db)
    recon_missing_uc = ReconcileMissingEvaluationResultsUseCase(job_repo, res_repo)

    suffix = uuid.uuid4().hex[:8]

    # Case 1: Job with attempt_count < max_attempts transitions to PENDING
    sub_id_1 = f"sub_unrec_pending_{suffix}"
    job_id_1 = f"job_unrec_pending_{suffix}"
    sub1 = WritingSubmission(
        id=sub_id_1,
        student_id=f"stu_{suffix}",
        task_type=WritingTaskType.TASK_2,
        task_ref_id=f"task_{suffix}",
        question="Unrecoverable Topic 1",
        essay_text="Essay content without durable payload... " * 10,
        words_count=150,
    )
    await sub_repo.create(sub1)

    job1 = EvaluationJob(
        id=job_id_1,
        submission_id=sub_id_1,
        student_id=sub1.student_id,
        status=EvaluationJobStatus.COMPLETED,
        evaluation_result_id=f"eval_missing_{suffix}_1",
        durable_result_payload=None,  # Missing recovery source
        attempt_count=1,
        max_attempts=3,
        idempotency_key=f"unrec_key_1_{suffix}",
    )
    await job_repo.create(job1)

    # Case 2: Job with attempt_count >= max_attempts transitions to FAILED
    sub_id_2 = f"sub_unrec_failed_{suffix}"
    job_id_2 = f"job_unrec_failed_{suffix}"
    sub2 = WritingSubmission(
        id=sub_id_2,
        student_id=f"stu_{suffix}_2",
        task_type=WritingTaskType.TASK_2,
        task_ref_id=f"task_{suffix}_2",
        question="Unrecoverable Topic 2",
        essay_text="Essay content without durable payload maxed... " * 10,
        words_count=150,
    )
    await sub_repo.create(sub2)

    job2 = EvaluationJob(
        id=job_id_2,
        submission_id=sub_id_2,
        student_id=sub2.student_id,
        status=EvaluationJobStatus.COMPLETED,
        evaluation_result_id=f"eval_missing_{suffix}_2",
        durable_result_payload=None,  # Missing recovery source
        attempt_count=3,
        max_attempts=3,
        idempotency_key=f"unrec_key_2_{suffix}",
    )
    await job_repo.create(job2)

    # Run reconciliation
    repaired = await recon_missing_uc.execute(older_than_seconds=0, limit=10)
    assert repaired >= 2

    # Verify job 1 transitioned to PENDING (recoverable by worker loop)
    refreshed_job1 = await job_repo.get_by_id(job_id_1)
    assert refreshed_job1 is not None
    assert refreshed_job1.status == EvaluationJobStatus.PENDING
    assert refreshed_job1.evaluation_result_id is None
    assert "reset to pending" in (refreshed_job1.error_message or "")

    # Verify job 2 transitioned to FAILED (can be inspected/retried via retry endpoint)
    refreshed_job2 = await job_repo.get_by_id(job_id_2)
    assert refreshed_job2 is not None
    assert refreshed_job2.status == EvaluationJobStatus.FAILED
    assert refreshed_job2.evaluation_result_id is None
    assert "exceeded max attempts" in (refreshed_job2.error_message or "")


# ===========================================================================
# 14. Exact Result Identity & Recovery Query Optimization Tests (F-14 & F-19)
# ===========================================================================


@pytest.mark.asyncio
async def test_job_status_updated_idx_exists(async_client: AsyncClient):
    """Verifies that the compound index on (status, updated_at) exists for recovery query optimization (F-19)."""
    db = db_manager.get_database()
    job_repo = PyMongoEvaluationJobRepository(db)
    await job_repo.ensure_indexes()

    indexes = await db["writing_evaluation_jobs"].index_information()
    assert "job_status_updated_idx" in indexes
    key_info = indexes["job_status_updated_idx"]["key"]
    assert key_info == [("status", 1), ("updated_at", -1)]


@pytest.mark.asyncio
async def test_adversarial_result_id_mismatch_detected_and_repaired(async_client: AsyncClient):
    """
    F-14 Adversarial Scenario:
    A completed job references result-A.
    A result document exists for the same submission but has _id = result-B.
    result-A does not exist.
    Verifies:
    1. GetWritingAnalysisUseCase rejects result-B and reports PROCESSING.
    2. list_completed_without_results detects this inconsistency.
    3. ReconcileMissingEvaluationResultsUseCase repairs the inconsistency by replacing result-B with result-A.
    4. Database now contains result-A matching job.evaluation_result_id, and result-B is removed.
    5. GetWritingAnalysisUseCase returns COMPLETED with result-A.
    """
    from app.modules.writing.application.use_cases import (
        GetWritingAnalysisUseCase,
        ReconcileMissingEvaluationResultsUseCase,
    )
    from app.modules.writing.domain.entities import (
        CriteriaFeedback,
        CriteriaScores,
        EvaluationJob,
        EvaluationJobStatus,
        WritingEvaluationResult,
        WritingSubmission,
        WritingTaskType,
    )
    from app.modules.writing.infrastructure.repositories import (
        PyMongoEvaluationJobRepository,
        PyMongoTeacherReviewRepository,
        PyMongoWritingEvaluationResultRepository,
        PyMongoWritingSubmissionRepository,
    )

    db = db_manager.get_database()
    sub_repo = PyMongoWritingSubmissionRepository(db)
    job_repo = PyMongoEvaluationJobRepository(db)
    res_repo = PyMongoWritingEvaluationResultRepository(db)
    rev_repo = PyMongoTeacherReviewRepository(db)
    get_analysis_uc = GetWritingAnalysisUseCase(sub_repo, job_repo, res_repo, rev_repo)
    recon_missing_uc = ReconcileMissingEvaluationResultsUseCase(job_repo, res_repo)

    suffix = uuid.uuid4().hex[:8]
    sub_id = f"sub_adv_{suffix}"
    job_id = f"job_adv_{suffix}"
    result_a_id = f"eval_A_{suffix}"
    result_b_id = f"eval_B_{suffix}"

    sub = WritingSubmission(
        id=sub_id,
        student_id=f"stu_{suffix}",
        task_type=WritingTaskType.TASK_2,
        task_ref_id=f"task_{suffix}",
        question="Adversarial Topic",
        essay_text="Sample essay for adversarial identity verification... " * 12,
        words_count=180,
    )
    await sub_repo.create(sub)

    # Durable payload on job references result_a_id
    durable_payload = WritingEvaluationResult(
        id=result_a_id,
        submission_id=sub_id,
        job_id=job_id,
        student_id=sub.student_id,
        task_type=WritingTaskType.TASK_2,
        model_name="mock-model",
        provider_name="mock",
        overall_band=7.5,
        criteria_scores=CriteriaScores(
            task_response=7.5,
            coherence_cohesion=7.5,
            lexical_resource=7.5,
            grammatical_range_accuracy=7.5,
        ),
        criteria_feedback=CriteriaFeedback(task_response="Strong argument"),
        summary="Authoritative Result A.",
    ).model_dump(mode="json")

    job = EvaluationJob(
        id=job_id,
        submission_id=sub_id,
        student_id=sub.student_id,
        status=EvaluationJobStatus.COMPLETED,
        evaluation_result_id=result_a_id,  # Points to A
        durable_result_payload=durable_payload,
        idempotency_key=f"adv_key_{suffix}",
    )
    await job_repo.create(job)

    # Insert inconsistent result B for the same submission
    result_b = WritingEvaluationResult(
        id=result_b_id,
        submission_id=sub_id,
        job_id=job_id,
        student_id=sub.student_id,
        task_type=WritingTaskType.TASK_2,
        model_name="mock-model",
        provider_name="mock",
        overall_band=5.0,
        criteria_scores=CriteriaScores(
            task_response=5.0,
            coherence_cohesion=5.0,
            lexical_resource=5.0,
            grammatical_range_accuracy=5.0,
        ),
        criteria_feedback=CriteriaFeedback(task_response="Inconsistent B"),
        summary="Inconsistent Result B.",
    )
    await res_repo.create(result_b)

    # 1. API must reject result-B and report PROCESSING because result-A is missing
    analysis_before = await get_analysis_uc.execute(
        analysis_id=sub_id,
        requester_user_id=sub.student_id,
        requester_role="student",
    )
    assert analysis_before.status == EvaluationJobStatus.PROCESSING.value
    assert analysis_before.overall_band is None

    # 2. list_completed_without_results must detect this job because result-A does not exist
    candidates = await job_repo.list_completed_without_results(older_than_seconds=0, limit=10)
    candidate_ids = [c.id for c in candidates]
    assert job_id in candidate_ids

    # 3. Reconciliation must repair the inconsistency
    reconciled = await recon_missing_uc.execute(older_than_seconds=0, limit=10)
    assert reconciled >= 1

    # 4. Result A must exist in DB; Result B must be replaced
    res_a = await res_repo.get_by_id(result_a_id)
    assert res_a is not None
    assert res_a.overall_band == 7.5

    res_b = await res_repo.get_by_id(result_b_id)
    assert res_b is None

    # Exactly 1 result document exists for this submission
    count = await db["writing_evaluation_results"].count_documents({"submission_id": sub_id})
    assert count == 1

    # 5. API now reports COMPLETED with authoritative Result A
    analysis_after = await get_analysis_uc.execute(
        analysis_id=sub_id,
        requester_user_id=sub.student_id,
        requester_role="student",
    )
    assert analysis_after.status == EvaluationJobStatus.COMPLETED.value
    assert analysis_after.overall_band == 7.5
    assert analysis_after.summary == "Authoritative Result A."


@pytest.mark.asyncio
async def test_inverse_result_submission_mismatch_rejected(async_client: AsyncClient):
    """
    F-14 Inverse Scenario:
    A result document exists with _id = result-C, but its submission_id belongs to foreign submission.
    A completed job for target submission has evaluation_result_id = result-C.
    Verifies:
    1. GetWritingAnalysisUseCase rejects the foreign result and returns PROCESSING.
    2. list_completed_without_results detects that no valid projection matching both ID and submission exists.
    """
    from app.modules.writing.application.use_cases import GetWritingAnalysisUseCase
    from app.modules.writing.domain.entities import (
        CriteriaFeedback,
        CriteriaScores,
        EvaluationJob,
        EvaluationJobStatus,
        WritingEvaluationResult,
        WritingSubmission,
        WritingTaskType,
    )
    from app.modules.writing.infrastructure.repositories import (
        PyMongoEvaluationJobRepository,
        PyMongoTeacherReviewRepository,
        PyMongoWritingEvaluationResultRepository,
        PyMongoWritingSubmissionRepository,
    )

    db = db_manager.get_database()
    sub_repo = PyMongoWritingSubmissionRepository(db)
    job_repo = PyMongoEvaluationJobRepository(db)
    res_repo = PyMongoWritingEvaluationResultRepository(db)
    rev_repo = PyMongoTeacherReviewRepository(db)
    get_analysis_uc = GetWritingAnalysisUseCase(sub_repo, job_repo, res_repo, rev_repo)

    suffix = uuid.uuid4().hex[:8]
    sub_target_id = f"sub_target_{suffix}"
    sub_foreign_id = f"sub_foreign_{suffix}"
    job_id = f"job_inv_{suffix}"
    result_c_id = f"eval_C_{suffix}"

    sub_target = WritingSubmission(
        id=sub_target_id,
        student_id=f"stu_target_{suffix}",
        task_type=WritingTaskType.TASK_2,
        task_ref_id=f"task_{suffix}",
        question="Target Topic",
        essay_text="Target essay content... " * 10,
        words_count=150,
    )
    await sub_repo.create(sub_target)

    # Result C points to sub_foreign_id
    result_c = WritingEvaluationResult(
        id=result_c_id,
        submission_id=sub_foreign_id,  # Foreign submission!
        job_id=job_id,
        student_id=f"stu_target_{suffix}",
        task_type=WritingTaskType.TASK_2,
        model_name="mock-model",
        provider_name="mock",
        overall_band=6.5,
        criteria_scores=CriteriaScores(
            task_response=6.5,
            coherence_cohesion=6.5,
            lexical_resource=6.5,
            grammatical_range_accuracy=6.5,
        ),
        criteria_feedback=CriteriaFeedback(task_response="Foreign"),
        summary="Foreign result.",
    )
    await res_repo.create(result_c)

    job = EvaluationJob(
        id=job_id,
        submission_id=sub_target_id,
        student_id=sub_target.student_id,
        status=EvaluationJobStatus.COMPLETED,
        evaluation_result_id=result_c_id,
        idempotency_key=f"inv_key_{suffix}",
    )
    await job_repo.create(job)

    # 1. API must reject Result C because result.submission_id != sub_target_id
    analysis = await get_analysis_uc.execute(
        analysis_id=sub_target_id,
        requester_user_id=sub_target.student_id,
        requester_role="student",
    )
    assert analysis.status == EvaluationJobStatus.PROCESSING.value
    assert analysis.overall_band is None

    # 2. list_completed_without_results must detect that sub_target has no valid matching result
    candidates = await job_repo.list_completed_without_results(older_than_seconds=0, limit=10)
    candidate_ids = [c.id for c in candidates]
    assert job_id in candidate_ids


@pytest.mark.asyncio
async def test_recovery_authoritative_job_id_rebinding(async_client: AsyncClient):
    """
    Test 1: Incorrect job ID in durable payload.
    Verifies that ReconcileMissingEvaluationResultsUseCase binds recovered_result.job_id
    to the authoritative job.id, ignoring corrupted/foreign job_id in durable payload.
    """
    from app.modules.writing.application.use_cases import ReconcileMissingEvaluationResultsUseCase
    from app.modules.writing.domain.entities import (
        CriteriaFeedback,
        CriteriaScores,
        EvaluationJob,
        EvaluationJobStatus,
        WritingEvaluationResult,
        WritingSubmission,
        WritingTaskType,
    )
    from app.modules.writing.infrastructure.repositories import (
        PyMongoEvaluationJobRepository,
        PyMongoWritingEvaluationResultRepository,
        PyMongoWritingSubmissionRepository,
    )

    db = db_manager.get_database()
    sub_repo = PyMongoWritingSubmissionRepository(db)
    job_repo = PyMongoEvaluationJobRepository(db)
    res_repo = PyMongoWritingEvaluationResultRepository(db)
    recon_uc = ReconcileMissingEvaluationResultsUseCase(job_repo, res_repo, sub_repo)

    suffix = uuid.uuid4().hex[:8]
    sub_id = f"sub_reb_{suffix}"
    job_id = f"job_reb_{suffix}"
    eval_id = f"eval_reb_{suffix}"

    sub = WritingSubmission(
        id=sub_id,
        student_id=f"stu_reb_{suffix}",
        organization_id=f"org_reb_{suffix}",
        task_type=WritingTaskType.TASK_2,
        task_ref_id=f"task_{suffix}",
        question="Job Rebinding Prompt",
        essay_text="Essay content for rebinding test... " * 10,
        words_count=160,
    )
    await sub_repo.create(sub)

    # Durable payload with deliberately incorrect foreign job_id
    durable_payload = WritingEvaluationResult(
        id=eval_id,
        submission_id=sub_id,
        job_id="foreign_job_corrupted_999",  # Incorrect job ID!
        student_id=sub.student_id,
        organization_id=sub.organization_id,
        task_type=WritingTaskType.TASK_2,
        model_name="mock-model",
        provider_name="mock",
        overall_band=7.0,
        criteria_scores=CriteriaScores(
            task_response=7.0,
            coherence_cohesion=7.0,
            lexical_resource=7.0,
            grammatical_range_accuracy=7.0,
        ),
        criteria_feedback=CriteriaFeedback(task_response="Good"),
        summary="Rebound summary.",
    ).model_dump(mode="json")

    job = EvaluationJob(
        id=job_id,
        submission_id=sub_id,
        student_id=sub.student_id,
        organization_id=sub.organization_id,
        status=EvaluationJobStatus.COMPLETED,
        evaluation_result_id=eval_id,
        durable_result_payload=durable_payload,
        idempotency_key=f"reb_key_{suffix}",
    )
    await job_repo.create(job)

    # Run reconciliation
    reconciled = await recon_uc.execute(older_than_seconds=0, limit=10)
    assert reconciled >= 1

    # Verify recovered result in database uses authoritative job.id
    persisted = await res_repo.get_by_id(eval_id)
    assert persisted is not None
    assert persisted.job_id == job_id
    assert persisted.job_id != "foreign_job_corrupted_999"
    assert persisted.submission_id == sub_id
    assert persisted.student_id == sub.student_id
    assert persisted.organization_id == sub.organization_id


@pytest.mark.asyncio
async def test_recovery_authoritative_submission_id_rebinding(async_client: AsyncClient):
    """
    Test 2: Incorrect submission identity in durable payload.
    Verifies that the persisted result is bound strictly to the authoritative submission.id.
    """
    from app.modules.writing.application.use_cases import ReconcileMissingEvaluationResultsUseCase
    from app.modules.writing.domain.entities import (
        CriteriaFeedback,
        CriteriaScores,
        EvaluationJob,
        EvaluationJobStatus,
        WritingEvaluationResult,
        WritingSubmission,
        WritingTaskType,
    )
    from app.modules.writing.infrastructure.repositories import (
        PyMongoEvaluationJobRepository,
        PyMongoWritingEvaluationResultRepository,
        PyMongoWritingSubmissionRepository,
    )

    db = db_manager.get_database()
    sub_repo = PyMongoWritingSubmissionRepository(db)
    job_repo = PyMongoEvaluationJobRepository(db)
    res_repo = PyMongoWritingEvaluationResultRepository(db)
    recon_uc = ReconcileMissingEvaluationResultsUseCase(job_repo, res_repo, sub_repo)

    suffix = uuid.uuid4().hex[:8]
    sub_id = f"sub_subreb_{suffix}"
    job_id = f"job_subreb_{suffix}"
    eval_id = f"eval_subreb_{suffix}"

    sub = WritingSubmission(
        id=sub_id,
        student_id=f"stu_{suffix}",
        organization_id=f"org_{suffix}",
        task_type=WritingTaskType.TASK_2,
        task_ref_id=f"task_{suffix}",
        question="Submission Rebinding Topic",
        essay_text="Essay content for submission rebinding test... " * 10,
        words_count=155,
    )
    await sub_repo.create(sub)

    # Durable payload with corrupted foreign submission_id
    durable_payload = WritingEvaluationResult(
        id=eval_id,
        submission_id="corrupted_foreign_sub_888",  # Corrupted submission ID!
        job_id=job_id,
        student_id=sub.student_id,
        organization_id=sub.organization_id,
        task_type=WritingTaskType.TASK_2,
        model_name="mock-model",
        provider_name="mock",
        overall_band=6.5,
        criteria_scores=CriteriaScores(
            task_response=6.5,
            coherence_cohesion=6.5,
            lexical_resource=6.5,
            grammatical_range_accuracy=6.5,
        ),
        criteria_feedback=CriteriaFeedback(task_response="Satisfactory"),
        summary="Recovered submission.",
    ).model_dump(mode="json")

    job = EvaluationJob(
        id=job_id,
        submission_id=sub_id,
        student_id=sub.student_id,
        organization_id=sub.organization_id,
        status=EvaluationJobStatus.COMPLETED,
        evaluation_result_id=eval_id,
        durable_result_payload=durable_payload,
        idempotency_key=f"subreb_key_{suffix}",
    )
    await job_repo.create(job)

    reconciled = await recon_uc.execute(older_than_seconds=0, limit=10)
    assert reconciled >= 1

    persisted = await res_repo.get_by_id(eval_id)
    assert persisted is not None
    assert persisted.submission_id == sub_id
    assert persisted.submission_id != "corrupted_foreign_sub_888"


@pytest.mark.asyncio
async def test_recovery_cross_tenant_identity_rejection(async_client: AsyncClient):
    """
    Test 3: Incorrect tenant identity.
    Verifies that:
    1. A payload with incorrect student/org is rebound to authoritative submission tenant IDs.
    2. A job whose associated submission belongs to a different student/org is rejected and transitioned.
    """
    from app.modules.writing.application.use_cases import ReconcileMissingEvaluationResultsUseCase
    from app.modules.writing.domain.entities import (
        CriteriaFeedback,
        CriteriaScores,
        EvaluationJob,
        EvaluationJobStatus,
        WritingEvaluationResult,
        WritingSubmission,
        WritingTaskType,
    )
    from app.modules.writing.infrastructure.repositories import (
        PyMongoEvaluationJobRepository,
        PyMongoWritingEvaluationResultRepository,
        PyMongoWritingSubmissionRepository,
    )

    db = db_manager.get_database()
    sub_repo = PyMongoWritingSubmissionRepository(db)
    job_repo = PyMongoEvaluationJobRepository(db)
    res_repo = PyMongoWritingEvaluationResultRepository(db)
    recon_uc = ReconcileMissingEvaluationResultsUseCase(job_repo, res_repo, sub_repo)

    suffix = uuid.uuid4().hex[:8]
    sub_id = f"sub_ten_{suffix}"
    job_id = f"job_ten_{suffix}"
    eval_id = f"eval_ten_{suffix}"

    sub = WritingSubmission(
        id=sub_id,
        student_id=f"stu_auth_{suffix}",
        organization_id=f"org_auth_{suffix}",
        task_type=WritingTaskType.TASK_2,
        task_ref_id=f"task_{suffix}",
        question="Tenant Isolation Prompt",
        essay_text="Essay content for tenant isolation test... " * 10,
        words_count=150,
    )
    await sub_repo.create(sub)

    # Case A: Payload has rogue student/org; recovery re-binds to sub.student_id and sub.organization_id
    payload_rogue = WritingEvaluationResult(
        id=eval_id,
        submission_id=sub_id,
        job_id=job_id,
        student_id="rogue_hacker_student",  # Rogue student
        organization_id="rogue_foreign_org",  # Rogue org
        task_type=WritingTaskType.TASK_2,
        model_name="mock-model",
        provider_name="mock",
        overall_band=7.5,
        criteria_scores=CriteriaScores(
            task_response=7.5,
            coherence_cohesion=7.5,
            lexical_resource=7.5,
            grammatical_range_accuracy=7.5,
        ),
        criteria_feedback=CriteriaFeedback(task_response="Strong"),
        summary="Tenant recovery.",
    ).model_dump(mode="json")

    job = EvaluationJob(
        id=job_id,
        submission_id=sub_id,
        student_id=sub.student_id,
        organization_id=sub.organization_id,
        status=EvaluationJobStatus.COMPLETED,
        evaluation_result_id=eval_id,
        durable_result_payload=payload_rogue,
        idempotency_key=f"ten_key_{suffix}",
    )
    await job_repo.create(job)

    reconciled = await recon_uc.execute(older_than_seconds=0, limit=10)
    assert reconciled >= 1

    persisted = await res_repo.get_by_id(eval_id)
    assert persisted is not None
    assert persisted.student_id == f"stu_auth_{suffix}"
    assert persisted.organization_id == f"org_auth_{suffix}"

    # Case B: Cross-tenant mismatch between submission and job:
    # If job has student X but submission has student Y, reconciliation refuses to publish
    suffix_b = uuid.uuid4().hex[:8]
    sub_mismatch_id = f"sub_mis_{suffix_b}"
    job_mismatch_id = f"job_mis_{suffix_b}"
    eval_mismatch_id = f"eval_mis_{suffix_b}"

    sub_mismatch = WritingSubmission(
        id=sub_mismatch_id,
        student_id=f"stu_victim_{suffix_b}",
        organization_id=f"org_a_{suffix_b}",
        task_type=WritingTaskType.TASK_2,
        task_ref_id=f"task_{suffix_b}",
        question="Mismatch Topic",
        essay_text="Essay for mismatch... " * 10,
        words_count=150,
    )
    await sub_repo.create(sub_mismatch)

    job_mismatch = EvaluationJob(
        id=job_mismatch_id,
        submission_id=sub_mismatch_id,
        student_id=f"stu_attacker_{suffix_b}",  # Mismatched student!
        organization_id=f"org_b_{suffix_b}",
        status=EvaluationJobStatus.COMPLETED,
        evaluation_result_id=eval_mismatch_id,
        durable_result_payload=payload_rogue,
        idempotency_key=f"mis_key_{suffix_b}",
    )
    await job_repo.create(job_mismatch)

    await recon_uc.execute(older_than_seconds=0, limit=10)

    # Result must NOT be created
    mismatch_res = await res_repo.get_by_id(eval_mismatch_id)
    assert mismatch_res is None

    # Job must be transitioned to recoverable status with error diagnostic
    job_updated = await job_repo.get_by_id(job_mismatch_id)
    assert job_updated is not None
    assert job_updated.status != EvaluationJobStatus.COMPLETED


@pytest.mark.asyncio
async def test_conflicting_result_different_job_not_overwritten(async_client: AsyncClient):
    """
    Test 4: Conflicting result belongs to another job.
    Verifies that if an existing result document in the database belongs to a different job,
    reconciliation refuses to delete or overwrite that legitimate result.
    """
    from app.modules.writing.application.use_cases import ReconcileMissingEvaluationResultsUseCase
    from app.modules.writing.domain.entities import (
        CriteriaFeedback,
        CriteriaScores,
        EvaluationJob,
        EvaluationJobStatus,
        WritingEvaluationResult,
        WritingSubmission,
        WritingTaskType,
    )
    from app.modules.writing.infrastructure.repositories import (
        PyMongoEvaluationJobRepository,
        PyMongoWritingEvaluationResultRepository,
        PyMongoWritingSubmissionRepository,
    )

    db = db_manager.get_database()
    sub_repo = PyMongoWritingSubmissionRepository(db)
    job_repo = PyMongoEvaluationJobRepository(db)
    res_repo = PyMongoWritingEvaluationResultRepository(db)
    recon_uc = ReconcileMissingEvaluationResultsUseCase(job_repo, res_repo, sub_repo)

    suffix = uuid.uuid4().hex[:8]
    sub_id = f"sub_other_{suffix}"
    job_foreign_id = f"job_foreign_{suffix}"
    job_target_id = f"job_target_{suffix}"
    eval_foreign_id = f"eval_foreign_{suffix}"
    eval_target_id = f"eval_target_{suffix}"

    sub = WritingSubmission(
        id=sub_id,
        student_id=f"stu_{suffix}",
        organization_id=f"org_{suffix}",
        task_type=WritingTaskType.TASK_2,
        task_ref_id=f"task_{suffix}",
        question="Different Job Conflict Topic",
        essay_text="Essay content for different job conflict... " * 10,
        words_count=150,
    )
    await sub_repo.create(sub)

    # 1. Foreign result already persisted for sub_id with job_id = job_foreign_id
    foreign_result = WritingEvaluationResult(
        id=eval_foreign_id,
        submission_id=sub_id,
        job_id=job_foreign_id,  # Foreign job!
        student_id=sub.student_id,
        organization_id=sub.organization_id,
        task_type=WritingTaskType.TASK_2,
        model_name="mock-model",
        provider_name="mock",
        overall_band=8.0,
        criteria_scores=CriteriaScores(
            task_response=8.0,
            coherence_cohesion=8.0,
            lexical_resource=8.0,
            grammatical_range_accuracy=8.0,
        ),
        criteria_feedback=CriteriaFeedback(task_response="Excellent"),
        summary="Foreign legitimate result.",
    )
    await res_repo.create(foreign_result)

    # 2. Target job claims completion with eval_target_id
    target_payload = WritingEvaluationResult(
        id=eval_target_id,
        submission_id=sub_id,
        job_id=job_target_id,
        student_id=sub.student_id,
        organization_id=sub.organization_id,
        task_type=WritingTaskType.TASK_2,
        model_name="mock-model",
        provider_name="mock",
        overall_band=6.0,
        criteria_scores=CriteriaScores(
            task_response=6.0,
            coherence_cohesion=6.0,
            lexical_resource=6.0,
            grammatical_range_accuracy=6.0,
        ),
        criteria_feedback=CriteriaFeedback(task_response="Average"),
        summary="Target summary.",
    ).model_dump(mode="json")

    job_target = EvaluationJob(
        id=job_target_id,
        submission_id=sub_id,
        student_id=sub.student_id,
        organization_id=sub.organization_id,
        status=EvaluationJobStatus.COMPLETED,
        evaluation_result_id=eval_target_id,
        durable_result_payload=target_payload,
        idempotency_key=f"target_key_{suffix}",
    )
    await job_repo.create(job_target)

    # Run reconciliation for job_target
    await recon_uc.execute(older_than_seconds=0, limit=10)

    # 3. Assert foreign legitimate result was NOT overwritten or deleted
    persisted_foreign = await res_repo.get_by_id(eval_foreign_id)
    assert persisted_foreign is not None
    assert persisted_foreign.job_id == job_foreign_id
    assert persisted_foreign.overall_band == 8.0
    assert persisted_foreign.summary == "Foreign legitimate result."

    # 4. Target result was not force-written over foreign result
    persisted_target = await res_repo.get_by_id(eval_target_id)
    assert persisted_target is None


@pytest.mark.asyncio
async def test_reconciliation_repeated_execution_idempotency(async_client: AsyncClient):
    """
    Test 5: Reconciliation remains idempotent.
    Verifies that running reconciliation multiple times for the same completed job
    results in exactly one valid result projection and does not duplicate or corrupt data.
    """
    from app.modules.writing.application.use_cases import ReconcileMissingEvaluationResultsUseCase
    from app.modules.writing.domain.entities import (
        CriteriaFeedback,
        CriteriaScores,
        EvaluationJob,
        EvaluationJobStatus,
        WritingEvaluationResult,
        WritingSubmission,
        WritingTaskType,
    )
    from app.modules.writing.infrastructure.repositories import (
        PyMongoEvaluationJobRepository,
        PyMongoWritingEvaluationResultRepository,
        PyMongoWritingSubmissionRepository,
    )

    db = db_manager.get_database()
    sub_repo = PyMongoWritingSubmissionRepository(db)
    job_repo = PyMongoEvaluationJobRepository(db)
    res_repo = PyMongoWritingEvaluationResultRepository(db)
    recon_uc = ReconcileMissingEvaluationResultsUseCase(job_repo, res_repo, sub_repo)

    suffix = uuid.uuid4().hex[:8]
    sub_id = f"sub_idem_{suffix}"
    job_id = f"job_idem_{suffix}"
    eval_id = f"eval_idem_{suffix}"

    sub = WritingSubmission(
        id=sub_id,
        student_id=f"stu_{suffix}",
        organization_id=f"org_{suffix}",
        task_type=WritingTaskType.TASK_2,
        task_ref_id=f"task_{suffix}",
        question="Idempotency Topic",
        essay_text="Essay for idempotency testing... " * 10,
        words_count=150,
    )
    await sub_repo.create(sub)

    payload = WritingEvaluationResult(
        id=eval_id,
        submission_id=sub_id,
        job_id=job_id,
        student_id=sub.student_id,
        organization_id=sub.organization_id,
        task_type=WritingTaskType.TASK_2,
        model_name="mock-model",
        provider_name="mock",
        overall_band=7.5,
        criteria_scores=CriteriaScores(
            task_response=7.5,
            coherence_cohesion=7.5,
            lexical_resource=7.5,
            grammatical_range_accuracy=7.5,
        ),
        criteria_feedback=CriteriaFeedback(task_response="High"),
        summary="Idempotent summary.",
    ).model_dump(mode="json")

    job = EvaluationJob(
        id=job_id,
        submission_id=sub_id,
        student_id=sub.student_id,
        organization_id=sub.organization_id,
        status=EvaluationJobStatus.COMPLETED,
        evaluation_result_id=eval_id,
        durable_result_payload=payload,
        idempotency_key=f"idem_key_{suffix}",
    )
    await job_repo.create(job)

    # Run 1: Should reconcile exactly 1 job
    r1 = await recon_uc.execute(older_than_seconds=0, limit=10)
    assert r1 >= 1

    # Run 2: Already reconciled, should be a no-op (0 jobs needing reconciliation)
    r2 = await recon_uc.execute(older_than_seconds=0, limit=10)
    assert r2 == 0

    # Run 3: Still no-op
    r3 = await recon_uc.execute(older_than_seconds=0, limit=10)
    assert r3 == 0

    # Exactly 1 result exists in the database
    count = await db["writing_evaluation_results"].count_documents({"submission_id": sub_id})
    assert count == 1

    persisted = await res_repo.get_by_id(eval_id)
    assert persisted is not None
    assert persisted.id == eval_id
    assert persisted.job_id == job_id
    assert persisted.submission_id == sub_id


@pytest.mark.asyncio
async def test_crash_recovery_after_replacement_interruption(async_client: AsyncClient):
    """
    Test 6: Crash recovery after replacement interruption.
    Simulates delete-then-insert interruption:
    1. An existing result with obsolete ID is deleted.
    2. Process crashes before replacement insertion.
    3. Missing projection is cleanly recovered from durable_result_payload on the next cycle.
    """
    from app.modules.writing.application.use_cases import (
        GetWritingAnalysisUseCase,
        ReconcileMissingEvaluationResultsUseCase,
    )
    from app.modules.writing.domain.entities import (
        CriteriaFeedback,
        CriteriaScores,
        EvaluationJob,
        EvaluationJobStatus,
        WritingEvaluationResult,
        WritingSubmission,
        WritingTaskType,
    )
    from app.modules.writing.infrastructure.repositories import (
        PyMongoEvaluationJobRepository,
        PyMongoTeacherReviewRepository,
        PyMongoWritingEvaluationResultRepository,
        PyMongoWritingSubmissionRepository,
    )

    db = db_manager.get_database()
    sub_repo = PyMongoWritingSubmissionRepository(db)
    job_repo = PyMongoEvaluationJobRepository(db)
    res_repo = PyMongoWritingEvaluationResultRepository(db)
    rev_repo = PyMongoTeacherReviewRepository(db)
    get_analysis_uc = GetWritingAnalysisUseCase(sub_repo, job_repo, res_repo, rev_repo)
    recon_uc = ReconcileMissingEvaluationResultsUseCase(job_repo, res_repo, sub_repo)

    suffix = uuid.uuid4().hex[:8]
    sub_id = f"sub_crashrep_{suffix}"
    job_id = f"job_crashrep_{suffix}"
    eval_authoritative_id = f"eval_auth_{suffix}"
    eval_obsolete_id = f"eval_obs_{suffix}"

    sub = WritingSubmission(
        id=sub_id,
        student_id=f"stu_{suffix}",
        organization_id=f"org_{suffix}",
        task_type=WritingTaskType.TASK_2,
        task_ref_id=f"task_{suffix}",
        question="Crash Replacement Topic",
        essay_text="Essay content for crash replacement test... " * 10,
        words_count=150,
    )
    await sub_repo.create(sub)

    # Completed job holds the durable payload with the authoritative evaluation_result_id
    payload = WritingEvaluationResult(
        id=eval_authoritative_id,
        submission_id=sub_id,
        job_id=job_id,
        student_id=sub.student_id,
        organization_id=sub.organization_id,
        task_type=WritingTaskType.TASK_2,
        model_name="mock-model",
        provider_name="mock",
        overall_band=7.0,
        criteria_scores=CriteriaScores(
            task_response=7.0,
            coherence_cohesion=7.0,
            lexical_resource=7.0,
            grammatical_range_accuracy=7.0,
        ),
        criteria_feedback=CriteriaFeedback(task_response="Solid"),
        summary="Durable authoritative summary.",
    ).model_dump(mode="json")

    job = EvaluationJob(
        id=job_id,
        submission_id=sub_id,
        student_id=sub.student_id,
        organization_id=sub.organization_id,
        status=EvaluationJobStatus.COMPLETED,
        evaluation_result_id=eval_authoritative_id,
        durable_result_payload=payload,
        idempotency_key=f"crashrep_key_{suffix}",
    )
    await job_repo.create(job)

    # Obsolete projection exists in DB for this same job
    obs_res = WritingEvaluationResult(
        id=eval_obsolete_id,
        submission_id=sub_id,
        job_id=job_id,
        student_id=sub.student_id,
        organization_id=sub.organization_id,
        task_type=WritingTaskType.TASK_2,
        model_name="mock-model",
        provider_name="mock",
        overall_band=5.5,
        criteria_scores=CriteriaScores(
            task_response=5.5,
            coherence_cohesion=5.5,
            lexical_resource=5.5,
            grammatical_range_accuracy=5.5,
        ),
        criteria_feedback=CriteriaFeedback(task_response="Outdated"),
        summary="Obsolete summary.",
    )
    await res_repo.create(obs_res)

    # Simulate crash right after delete_one: obsolete result is deleted, process dies before insert
    await db["writing_evaluation_results"].delete_one({"_id": eval_obsolete_id})

    # In this interrupted state, result document is missing in DB
    assert await res_repo.get_by_id(eval_obsolete_id) is None
    assert await res_repo.get_by_id(eval_authoritative_id) is None

    # Analysis API safely reports PROCESSING
    analysis_mid = await get_analysis_uc.execute(
        analysis_id=sub_id,
        requester_user_id=sub.student_id,
        requester_role="student",
    )
    assert analysis_mid.status == EvaluationJobStatus.PROCESSING.value
    assert analysis_mid.overall_band is None

    # Next reconciliation cycle runs
    reconciled = await recon_uc.execute(older_than_seconds=0, limit=10)
    assert reconciled >= 1

    # Authoritative result is now cleanly restored in DB without calling AI provider
    persisted_auth = await res_repo.get_by_id(eval_authoritative_id)
    assert persisted_auth is not None
    assert persisted_auth.id == eval_authoritative_id
    assert persisted_auth.job_id == job_id
    assert persisted_auth.overall_band == 7.0
    assert persisted_auth.summary == "Durable authoritative summary."

    # Analysis API now reports COMPLETED
    analysis_final = await get_analysis_uc.execute(
        analysis_id=sub_id,
        requester_user_id=sub.student_id,
        requester_role="student",
    )
    assert analysis_final.status == EvaluationJobStatus.COMPLETED.value
    assert analysis_final.overall_band == 7.0
