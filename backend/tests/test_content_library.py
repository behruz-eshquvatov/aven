import uuid
from datetime import UTC, datetime

import pytest
from httpx import AsyncClient

from app.core.security import create_access_token
from app.infrastructure.database import db_manager


@pytest.fixture
async def listening_catalog_blocks(async_client: AsyncClient):
    db = db_manager.get_database()
    prefix = f"test_list_cat_{uuid.uuid4().hex}"
    first, second = f"{prefix}_1-6", f"{prefix}_7-10"
    await db["listening_blocks"].insert_many(
        [
            {
                "_id": block_id,
                "blockType": "form_completion",
                "questionFamily": "gap_fill",
                "instruction": {"text": "Complete the form.", "maxWords": 1},
                "questions": [
                    {"id": f"q{number}", "number": number, "answer": f"sample{number}"}
                    for number in range(start, end + 1)
                ],
            }
            for block_id, start, end in ((first, 1, 6), (second, 7, 10))
        ]
    )
    await db["listening_audios"].insert_one({"_id": first, "audioData": b"fixture"})
    try:
        yield prefix, first, second
    finally:
        await db["listening_tests"].delete_one({"_id": prefix})
        await db["listening_audios"].delete_one({"_id": first})
        await db["listening_blocks"].delete_many({"_id": {"$in": [first, second]}})


@pytest.mark.asyncio
async def test_listening_tests_catalog_and_part_groups(
    async_client: AsyncClient, listening_catalog_blocks: tuple[str, str, str]
):
    """Test GET /api/v1/listening-tests and /api/v1/listening-tests/part-groups."""
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:6]
    test_id, first, second = listening_catalog_blocks

    # Ensure a published test exists
    await db["listening_tests"].insert_one(
        {
            "_id": test_id,
            "title": f"Catalog Test {suffix}",
            "section": "listening",
            "module": "academic",
            "totalQuestions": 40,
            "status": "published",
            "parts": [
                {
                    "partNumber": 1,
                    "questionRange": {"start": 1, "end": 10},
                    "blocks": [
                        {"blockId": first, "audioRef": first, "order": 1},
                        {"blockId": second, "audioRef": second, "order": 2},
                    ],
                }
            ],
            "createdAt": datetime.now(UTC),
            "updatedAt": datetime.now(UTC),
        }
    )

    # 1. List listening tests
    res = await async_client.get("/api/v1/listening-tests?status=published&page=1&limit=10")
    assert res.status_code == 200
    data = res.json()
    assert "tests" in data
    assert "pagination" in data
    assert data["count"] >= 1
    matched = [t for t in data["tests"] if t["_id"] == test_id]
    assert len(matched) == 1
    t = matched[0]
    assert t["title"] == f"Catalog Test {suffix}"
    assert t["partsCount"] == 1
    assert t["totalBlocks"] == 2
    assert t["progressStatus"] == "available"
    assert t["accessStatus"] == "unlocked"

    # 2. Part groups
    res_parts = await async_client.get("/api/v1/listening-tests/part-groups?status=published")
    assert res_parts.status_code == 200
    parts_data = res_parts.json()
    assert "groups" in parts_data
    part_matched = [g for g in parts_data["groups"] if g["testId"] == test_id]
    assert len(part_matched) == 1
    g = part_matched[0]
    assert g["taskId"] == f"{test_id}::1"
    assert g["blocksCount"] == 2
    assert g["totalQuestionsInBlocks"] >= 6
    assert g["progressStatus"] == "available"

    # 3. Test detail
    res_detail = await async_client.get(f"/api/v1/listening-tests/{test_id}")
    assert res_detail.status_code == 200
    detail_data = res_detail.json()
    assert detail_data["test"]["_id"] == test_id
    assert len(detail_data["test"]["parts"]) == 1
    assert len(detail_data["test"]["parts"][0]["blocks"]) == 2

    # 4. 404 for missing test
    res_404 = await async_client.get("/api/v1/listening-tests/non_existent_id_9999")
    assert res_404.status_code == 404


@pytest.mark.asyncio
async def test_listening_blocks_and_practice(
    async_client: AsyncClient, listening_catalog_blocks: tuple[str, str, str]
):
    """Test GET /api/v1/listening-blocks, /families, /practice, and /{blockId}."""
    _, block_id, _ = listening_catalog_blocks
    # 1. Families
    res_fam = await async_client.get("/api/v1/listening-blocks/families")
    assert res_fam.status_code == 200
    fam_data = res_fam.json()
    assert "families" in fam_data
    assert fam_data["count"] >= 1

    # 2. Practice with valid blockTypes
    res_prac = await async_client.get(
        "/api/v1/listening-blocks/practice?blockTypes=form_completion"
    )
    assert res_prac.status_code == 200
    prac_data = res_prac.json()
    assert "blocks" in prac_data
    assert prac_data["count"] >= 1

    # 3. Practice missing blockTypes returns 400
    res_bad = await async_client.get("/api/v1/listening-blocks/practice")
    assert res_bad.status_code == 400

    # 4. Get block by ID (COMPAT-01: wrapped response contract + SEC-01 answer-key stripping)
    res_block = await async_client.get(f"/api/v1/listening-blocks/{block_id}")
    assert res_block.status_code == 200
    b_data = res_block.json()
    assert b_data["_id"] == block_id
    assert b_data["blockType"] == "form_completion"
    assert b_data["questionsCount"] == 6

    # Verify COMPAT-01: wrapped block and audio structures for StudentListeningBlockPage
    assert "block" in b_data
    assert b_data["block"]["_id"] == block_id
    assert "audio" in b_data
    assert b_data["audio"]["exists"] is True
    assert f"/api/v1/listening-blocks/{block_id}/audio" in b_data["audio"]["streamPath"]

    # Verify SEC-01: Answer keys strictly stripped from question documents
    for q in b_data["block"]["questions"]:
        assert "answer" not in q
        assert "answers" not in q
        assert "acceptedAnswers" not in q

    # 5. Missing block returns 404
    res_block_404 = await async_client.get("/api/v1/listening-blocks/non_existent_block_999")
    assert res_block_404.status_code == 404


@pytest.mark.asyncio
async def test_listening_block_legacy_submission_alias(
    async_client: AsyncClient, listening_catalog_blocks: tuple[str, str, str]
):
    """Test POST /api/v1/listening-blocks/{blockId}/submit (COMPAT-02: score fields in attempt)."""
    suffix = uuid.uuid4().hex[:6]
    student_id = f"usr_stu_block_{suffix}"
    token = create_access_token(student_id, f"stu_{suffix}@test.com", "student")
    headers = {"Authorization": f"Bearer {token}"}
    _, block_id, _ = listening_catalog_blocks

    payload = {
        "submitReason": "manual",
        "timeSpentSeconds": 180,
        "answers": {f"q{number}": f"sample{number}" for number in range(1, 5)},
    }

    res = await async_client.post(
        f"/api/v1/listening-blocks/{block_id}/submit",
        json=payload,
        headers=headers,
    )
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert data["attempt"]["testId"] == block_id
    assert data["attempt"]["status"] in ("submitted", "completed")

    # Verify COMPAT-02: attempt contains correctCount and totalQuestions for frontend modal
    assert data["attempt"]["correctCount"] == 4
    assert data["attempt"]["totalQuestions"] == 6
    assert round(data["attempt"]["percentage"]) == 67
    assert data["attempt"]["score"] == 4

    assert data["evaluation"]["rawScore"] == 4
    assert data["evaluation"]["totalQuestions"] == 6


@pytest.mark.asyncio
async def test_reading_catalogs_and_submission(async_client: AsyncClient):
    """Test Reading full tests, passages-with-blocks, practice, and submission alias."""
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:6]
    test_id = f"read_test_{suffix}"
    passage_id = f"read_p1_{suffix}"
    block_id = f"read_b1_{suffix}"

    # Seed reading block
    await db["reading_blocks"].insert_one(
        {
            "_id": block_id,
            "passageId": passage_id,
            "blockType": "summary_completion",
            "questionFamily": "gap_fill",
            "status": "published",
            "instruction": {"text": "Complete summary with ONE WORD", "maxWords": 1},
            "questions": [
                {"id": "q1", "number": 1, "answer": ["solar"]},
                {"id": "q2", "number": 2, "answer": ["battery"]},
            ],
        }
    )

    # Seed reading passage
    await db["reading_passages"].insert_one(
        {
            "_id": passage_id,
            "passageNumber": 1,
            "title": f"Renewable Energy {suffix}",
            "text": "Passage text about renewable solar power and battery storage.",
            "status": "published",
        }
    )

    # Seed reading test
    await db["reading_tests"].insert_one(
        {
            "_id": test_id,
            "title": f"Reading Test {suffix}",
            "testNumber": 10,
            "status": "published",
            "totalQuestions": 2,
            "passages": [
                {
                    "passageId": passage_id,
                    "passageNumber": 1,
                    "questionRange": {"start": 1, "end": 2},
                    "blocks": [{"blockId": block_id, "order": 1}],
                }
            ],
            "createdAt": datetime.now(UTC),
            "updatedAt": datetime.now(UTC),
        }
    )

    # 1. List full reading tests
    res_list = await async_client.get("/api/v1/reading/full-tests?status=published")
    assert res_list.status_code == 200
    list_data = res_list.json()
    assert "tests" in list_data
    matched = [t for t in list_data["tests"] if t["_id"] == test_id]
    assert len(matched) == 1
    assert matched[0]["passagesCount"] == 1

    # 2. Get reading test detail (SEC-01: answer keys stripped)
    res_detail = await async_client.get(f"/api/v1/reading/full-tests/{test_id}")
    assert res_detail.status_code == 200
    detail_data = res_detail.json()
    assert detail_data["test"]["_id"] == test_id
    assert len(detail_data["test"]["passages"]) == 1
    assert detail_data["test"]["passages"][0]["passage"]["title"] == f"Renewable Energy {suffix}"
    # Verify SEC-01 answer keys are not in reading test blocks
    q_item = detail_data["test"]["passages"][0]["blocks"][0]["questions"][0]
    assert "answer" not in q_item
    assert "answers" not in q_item
    assert "acceptedAnswers" not in q_item

    # 3. Reading passages with blocks (SEC-01: answer keys stripped)
    res_passages = await async_client.get(f"/api/v1/reading/passages-with-blocks?testId={test_id}")
    assert res_passages.status_code == 200
    p_data = res_passages.json()
    assert len(p_data["passages"]) == 1
    assert len(p_data["passages"][0]["blocks"]) == 1
    p_q = p_data["passages"][0]["blocks"][0]["questions"][0]
    assert "answer" not in p_q
    assert "answers" not in p_q

    # 4. Reading practice (SEC-01: answer keys stripped)
    res_prac = await async_client.get("/api/v1/reading/practice?questionFamily=gap_fill")
    assert res_prac.status_code == 200
    prac_data = res_prac.json()
    assert "groups" in prac_data
    matched_groups = [g for g in prac_data["groups"] if g["passageId"] == passage_id]
    assert len(matched_groups) >= 1
    prac_q = matched_groups[0]["blocks"][0]["questions"][0]
    assert "answer" not in prac_q

    # 5. Legacy reading submission alias (with answers dictionary)
    student_id = f"usr_stu_read_{suffix}"
    token = create_access_token(student_id, f"stu_{suffix}@test.com", "student")
    headers = {"Authorization": f"Bearer {token}"}

    submit_payload = {
        "submitReason": "manual",
        "timeSpentSeconds": 600,
        "answers": {
            "q1": "solar",
            "q2": "battery",
        },
    }
    res_submit = await async_client.post(
        f"/api/v1/reading/full-tests/{test_id}/submit",
        json=submit_payload,
        headers=headers,
    )
    assert res_submit.status_code == 200
    sub_data = res_submit.json()
    assert sub_data["success"] is True
    assert sub_data["attempt"]["testId"] == test_id
    assert sub_data["attempt"]["status"] in ("submitted", "completed")
    assert sub_data["attempt"]["correctCount"] == 2
    assert sub_data["evaluation"]["rawScore"] == 2
    assert sub_data["evaluation"]["totalQuestions"] == 2

    # 6. COMPAT-03: Real React Frontend Submission (StudentReadingFullPassagesPage.jsx)
    # The frontend submits `evaluation.answerItems` without a top-level `answers` dict!
    student_id_2 = f"usr_stu_read_react_{suffix}"
    token_2 = create_access_token(student_id_2, f"stu_react_{suffix}@test.com", "student")
    headers_2 = {"Authorization": f"Bearer {token_2}"}

    react_payload = {
        "attemptCategory": "additional",
        "sourceType": "reading_full",
        "submitReason": "manual",
        "forceReason": "",
        "totalTimeSpentSeconds": 540,
        "passageTiming": [{"passageNumber": 1, "seconds": 540}],
        "evaluation": {
            "totalQuestions": 2,
            "correctCount": 2,
            "percentage": 100,
            "answerItems": [
                {
                    "section": "reading",
                    "questionFamily": "gap_fill",
                    "blockType": "summary_completion",
                    "questionNumber": 1,
                    "studentAnswer": "solar",
                    "questionId": "q1",
                },
                {
                    "section": "reading",
                    "questionFamily": "gap_fill",
                    "blockType": "summary_completion",
                    "questionNumber": 2,
                    "studentAnswer": "battery",
                    "questionId": "q2",
                },
            ],
        },
    }

    res_react = await async_client.post(
        f"/api/v1/reading/full-tests/{test_id}/submit",
        json=react_payload,
        headers=headers_2,
    )
    assert res_react.status_code == 200
    react_sub = res_react.json()
    assert react_sub["success"] is True
    assert react_sub["evaluation"]["rawScore"] == 2
    assert react_sub["evaluation"]["totalQuestions"] == 2
    assert react_sub["attempt"]["correctCount"] == 2
    assert react_sub["attempt"]["resultAttemptNumber"] >= 1
