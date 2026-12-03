from datetime import UTC, datetime
from functools import partial
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse
from pymongo.asynchronous.database import AsyncDatabase

from app.core.dependencies import AuthenticatedUser, get_catalog_user, get_current_user, get_db
from app.modules.assignments.public import (
    PRACTICE_LOCKED_MESSAGE,
    AssignmentService,
    resolve_practice_key,
)
from app.modules.examinations.application.catalog_dtos import ListeningPartResponseDTO
from app.modules.examinations.application.catalog_use_cases import (
    GetListeningBlockDetailUseCase,
    GetListeningTestDetailUseCase,
    GetReadingTestDetailUseCase,
    ListListeningBlocksUseCase,
    ListListeningFamiliesUseCase,
    ListListeningPartGroupsUseCase,
    ListListeningPracticeBlocksUseCase,
    ListListeningTestsUseCase,
    ListReadingPassagesWithBlocksUseCase,
    ListReadingPracticeGroupsUseCase,
    ListReadingTestsUseCase,
)
from app.modules.examinations.application.dtos import (
    AttemptResultDTO,
    StartAttemptCommand,
    SubmitAttemptCommand,
)
from app.modules.examinations.application.listening_part import (
    GetListeningPart,
    InvalidListeningPart,
    ListeningPartNotFound,
)
from app.modules.examinations.application.use_cases import (
    StartExaminationAttemptUseCase,
    SubmitExaminationAttemptUseCase,
)
from app.modules.examinations.domain.entities import SectionType
from app.modules.examinations.infrastructure.catalog_repository import PyMongoCatalogRepository
from app.modules.examinations.infrastructure.content_repository import (
    PyMongoContentRepository,
)
from app.modules.examinations.infrastructure.repositories import (
    PyMongoExaminationAttemptRepository,
)
from app.modules.examinations.presentation.audio import stream_audio_response
from app.modules.study_activity.public import StudyActivityService

legacy_listening_router = APIRouter(prefix="/listening-tests", tags=["LegacyListening"])
legacy_listening_blocks_router = APIRouter(
    prefix="/listening-blocks", tags=["LegacyListeningBlocks"]
)
legacy_reading_router = APIRouter(prefix="/reading", tags=["LegacyReading"])


def _parse_csv(val: str | None) -> list[str]:
    if not val:
        return []
    return [item.strip() for item in val.split(",") if item.strip()]


async def _set_practice_progress(
    db: AsyncDatabase,
    repo: PyMongoCatalogRepository,
    user: AuthenticatedUser | None,
    source: str,
    rows: list[dict[str, Any]],
    *,
    ref_field: str = "_id",
    ref_override: str | None = None,
    practice_key: str | None = None,
    families: tuple[str, ...] = (),
) -> None:
    if not user or user.role != "student" or not rows:
        return
    task_type = source.split("_", 1)[0]
    canonical_key, canonical_families = resolve_practice_key(
        task_type, {"practiceKey": practice_key}
    )
    refs = await repo.list_additional_task_refs(source, canonical_families or families)
    statuses = await AssignmentService.get_practice_statuses(
        db, user.id, task_type, source, refs, canonical_key
    )
    for row in rows:
        ref = ref_override or str(row.get(ref_field, ""))
        progress = statuses.get(ref, "locked")
        access = "locked" if progress == "locked" else "unlocked"
        row.update(
            progressStatus=progress,
            accessStatus=access,
            progression={"status": progress, "accessStatus": access},
        )
    positions = {ref: index for index, ref in enumerate(refs)}
    rows.sort(key=lambda row: positions.get(str(row.get(ref_field, "")), len(positions)))


async def _check_practice_submission(
    db: AsyncDatabase, user: AuthenticatedUser, source: str, ref: str, practice_key: str = ""
) -> None:
    row = {"_id": ref}
    await _set_practice_progress(
        db, PyMongoCatalogRepository(db), user, source, [row], practice_key=practice_key
    )
    if row.get("progressStatus") == "locked":
        raise HTTPException(status_code=403, detail=PRACTICE_LOCKED_MESSAGE)


async def _record_practice_submission(
    db: AsyncDatabase,
    user: AuthenticatedUser,
    result: AttemptResultDTO,
    source: str,
    practice_key: str = "",
) -> int:
    submitted_at = result.submitted_at or datetime.now(UTC)
    evaluation = result.evaluation
    saved = await AssignmentService.record_practice_exam_attempt(
        db,
        result.id,
        {
            "studentUserId": user.id,
            "studentEmail": user.email,
            "sourceType": source,
            "taskType": source.split("_", 1)[0],
            "taskRefId": result.test_id,
            "taskLabel": result.test_title,
            "submitReason": result.submit_reason or "manual",
            "score": {
                "band": evaluation.band_score,
                "percentage": evaluation.percentage,
                "correctCount": evaluation.raw_score,
                "incorrectCount": evaluation.incorrect_count,
                "totalQuestions": evaluation.total_questions,
            },
            "payload": {"practiceKey": practice_key},
            "sourceRefs": {"examinationAttemptId": result.id},
            "submittedAt": submitted_at,
            "createdAt": submitted_at,
            "updatedAt": submitted_at,
        },
    )
    return saved["attemptNumber"]


# ==============================================================================
# LISTENING TESTS CATALOG ENDPOINTS
# ==============================================================================


@legacy_listening_router.get("", status_code=status.HTTP_200_OK)
async def list_listening_tests(
    status_filter: str | None = Query("published", alias="status"),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    db: AsyncDatabase = Depends(get_db),
    user: AuthenticatedUser | None = Depends(get_catalog_user),
):
    repo = PyMongoCatalogRepository(db)
    use_case = ListListeningTestsUseCase(repo)
    result = await use_case.execute(status=status_filter, page=page, limit=limit)
    await _set_practice_progress(db, repo, user, "listening_full", result["tests"])
    return result


@legacy_listening_router.get("/part-groups", status_code=status.HTTP_200_OK)
async def list_listening_part_groups(
    status_filter: str | None = Query("published", alias="status"),
    db: AsyncDatabase = Depends(get_db),
    user: AuthenticatedUser | None = Depends(get_catalog_user),
):
    repo = PyMongoCatalogRepository(db)
    use_case = ListListeningPartGroupsUseCase(repo)
    result = await use_case.execute(status=status_filter)
    await _set_practice_progress(
        db, repo, user, "listening_part", result["groups"], ref_field="taskRefId"
    )
    return result


@legacy_listening_router.get("/{test_id}", status_code=status.HTTP_200_OK)
async def get_listening_test_by_id(
    test_id: str,
    status_filter: str | None = Query(None, alias="status"),
    part_number: int | None = Query(None, alias="partNumber", ge=1),
    db: AsyncDatabase = Depends(get_db),
    user: AuthenticatedUser | None = Depends(get_catalog_user),
):
    repo = PyMongoCatalogRepository(db)
    use_case = GetListeningTestDetailUseCase(repo)
    result = await use_case.execute(test_id=test_id, status=status_filter)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Listening test '{test_id}' not found.",
        )
    if part_number is None:
        await _set_practice_progress(db, repo, user, "listening_full", [result["test"]])
    else:
        await _set_practice_progress(
            db,
            repo,
            user,
            "listening_part",
            [result["test"]],
            ref_override=f"{test_id}::part:{part_number}",
        )
    return result


@legacy_listening_router.get(
    "/{test_id}/parts/{part_number}",
    response_model=ListeningPartResponseDTO,
    responses={
        400: {"description": "Part number is invalid"},
        404: {"description": "Listening test or part is missing"},
    },
)
async def get_listening_test_part(
    test_id: str,
    part_number: str,
    status_filter: str | None = Query(None, alias="status"),
    db: AsyncDatabase = Depends(get_db),
    user: AuthenticatedUser | None = Depends(get_catalog_user),
) -> ListeningPartResponseDTO | JSONResponse:
    """Return a Listening practice part with block metadata and the student's progression."""
    use_case = GetListeningPart(
        PyMongoCatalogRepository(db), partial(AssignmentService.get_listening_part_completions, db)
    )
    try:
        return await use_case.execute(
            test_id, part_number, status_filter, user.id if user else None
        )
    except InvalidListeningPart as exc:
        return JSONResponse(status_code=400, content={"message": str(exc)})
    except ListeningPartNotFound as exc:
        return JSONResponse(status_code=404, content={"message": str(exc)})


@legacy_listening_router.post(
    "/{test_id}/submit",
    status_code=status.HTTP_200_OK,
)
async def legacy_submit_listening_test(
    test_id: str,
    body: dict[str, Any],
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    """Legacy backward-compatible endpoint for listening test submission."""
    source = "listening_full"
    practice_key = ""
    is_practice = (
        current_user.role == "student"
        and body.get("attemptCategory") == "additional"
        and body.get("sourceType") == source
    )
    if is_practice:
        await _check_practice_submission(db, current_user, source, test_id, practice_key)

    attempt_repo = PyMongoExaminationAttemptRepository(db)
    content_repo = PyMongoContentRepository(db)
    study_activity = StudyActivityService(db)

    active = await attempt_repo.get_active_attempt(current_user.id, test_id)
    if not active:
        start_uc = StartExaminationAttemptUseCase(attempt_repo, content_repo)
        active_dto = await start_uc.execute(
            StartAttemptCommand(
                test_id=test_id,
                student_id=current_user.id,
                section=SectionType.LISTENING,
                organization_id=current_user.organization_id,
            )
        )
        attempt_id = active_dto.id
    else:
        attempt_id = active.id

    answers = body.get("answers") or {}
    if not answers and "blockResults" in body:
        for b in body.get("blockResults", []):
            if isinstance(b, dict) and "answers" in b:
                for q_id, v in b["answers"].items():
                    answers[q_id] = v

    submit_uc = SubmitExaminationAttemptUseCase(attempt_repo, study_activity)
    submit_cmd = SubmitAttemptCommand(
        attempt_id=attempt_id,
        student_id=current_user.id,
        submit_reason=body.get("submitReason", "manual"),
        final_answers=answers if answers else None,
    )
    res = await submit_uc.execute(submit_cmd)
    result_attempt_number = res.attempt_number
    if is_practice:
        result_attempt_number = await _record_practice_submission(
            db, current_user, res, source, practice_key
        )

    return {
        "success": True,
        "attempt": {
            "id": res.id,
            "testId": res.test_id,
            "status": res.status,
            "attemptNumber": res.attempt_number,
            "resultAttemptNumber": result_attempt_number,
        },
        "evaluation": {
            "rawScore": res.evaluation.raw_score,
            "totalQuestions": res.evaluation.total_questions,
            "percentage": res.evaluation.percentage,
            "band": res.evaluation.band_score,
            "incorrectItems": [
                {
                    "questionNumber": r.question_number,
                    "studentAnswer": r.student_answer,
                    "acceptedAnswers": r.accepted_answers,
                }
                for r in res.evaluation.results
                if not r.is_correct
            ],
        },
    }


# ==============================================================================
# LISTENING BLOCKS CATALOG ENDPOINTS
# ==============================================================================


@legacy_listening_blocks_router.get("/families", status_code=status.HTTP_200_OK)
async def list_listening_question_families(
    block_type: str | None = Query(None, alias="blockType"),
    db: AsyncDatabase = Depends(get_db),
    _user: AuthenticatedUser | None = Depends(get_catalog_user),
):
    repo = PyMongoCatalogRepository(db)
    use_case = ListListeningFamiliesUseCase(repo)
    return await use_case.execute(block_type=block_type)


@legacy_listening_blocks_router.get("/practice", status_code=status.HTTP_200_OK)
async def list_listening_practice_blocks(
    block_type: str | None = Query(None, alias="blockType"),
    block_types: str | None = Query(None, alias="blockTypes"),
    practice_key: str | None = Query(None, alias="practiceKey"),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    db: AsyncDatabase = Depends(get_db),
    user: AuthenticatedUser | None = Depends(get_catalog_user),
):
    all_block_types = list(set(_parse_csv(block_type) + _parse_csv(block_types)))
    if not all_block_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one block type is required. Use blockTypes=type_a,type_b.",
        )

    repo = PyMongoCatalogRepository(db)
    use_case = ListListeningPracticeBlocksUseCase(repo)
    result = await use_case.execute(block_types=all_block_types, page=page, limit=limit)
    await _set_practice_progress(
        db,
        repo,
        user,
        "listening_question_family",
        result["blocks"],
        practice_key=practice_key,
        families=tuple(all_block_types),
    )
    return result


@legacy_listening_blocks_router.get("/{block_id}/audio")
@legacy_listening_blocks_router.head("/{block_id}/audio")
async def legacy_stream_listening_block_audio(
    block_id: str,
    request: Request,
    db: AsyncDatabase = Depends(get_db),
):
    return await stream_audio_response(block_id, request, db)


@legacy_listening_blocks_router.get(
    "/{block_id}/attempts/latest",
    status_code=status.HTTP_200_OK,
)
async def get_latest_listening_block_attempt(
    block_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    """Retrieve the student's latest attempt for a single listening block."""
    attempt_repo = PyMongoExaminationAttemptRepository(db)
    latest = await attempt_repo.get_latest_block_attempt(current_user.id, block_id)
    return {"attempt": latest}


@legacy_listening_blocks_router.get("/{block_id}", status_code=status.HTTP_200_OK)
async def get_listening_block_by_id(
    block_id: str,
    practice_key: str | None = Query(None, alias="practiceKey"),
    db: AsyncDatabase = Depends(get_db),
    user: AuthenticatedUser | None = Depends(get_catalog_user),
):
    repo = PyMongoCatalogRepository(db)
    use_case = GetListeningBlockDetailUseCase(repo)
    block = await use_case.execute(block_id=block_id)
    if not block:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Listening block '{block_id}' not found.",
        )
    source = "listening_question_family" if practice_key else "listening_block"
    await _set_practice_progress(db, repo, user, source, [block], practice_key=practice_key)
    has_audio = block.get("hasAudio", False)
    audio_info = {
        "exists": has_audio,
        "mimeType": "audio/mpeg",
        "streamPath": f"/api/v1/listening-blocks/{block_id}/audio",
        "sourceCollection": "listening_blocks",
    }
    return {
        "block": block,
        "audio": audio_info,
        **block,
    }


@legacy_listening_blocks_router.post(
    "/{block_id}/submit",
    status_code=status.HTTP_200_OK,
)
async def legacy_submit_listening_block(
    block_id: str,
    body: dict[str, Any],
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    """Legacy submission alias for single listening block attempts."""
    source = "listening_block"
    practice_key = ""
    if body.get("sourceType") == "listening_question_family":
        source = "listening_question_family"
        practice_key, _ = resolve_practice_key("listening", body)
    is_practice = (
        current_user.role == "student"
        and body.get("attemptCategory") == "additional"
        and body.get("sourceType") == source
    )
    if is_practice:
        await _check_practice_submission(db, current_user, source, block_id, practice_key)

    attempt_repo = PyMongoExaminationAttemptRepository(db)
    content_repo = PyMongoContentRepository(db)
    study_activity = StudyActivityService(db)

    active = await attempt_repo.get_active_attempt(current_user.id, block_id)
    if not active:
        start_uc = StartExaminationAttemptUseCase(attempt_repo, content_repo)
        active_dto = await start_uc.execute(
            StartAttemptCommand(
                test_id=block_id,
                student_id=current_user.id,
                section=SectionType.LISTENING,
                organization_id=current_user.organization_id,
            )
        )
        attempt_id = active_dto.id
    else:
        attempt_id = active.id

    answers = body.get("answers") or {}
    if isinstance(answers, list):
        parsed_answers = {}
        for item in answers:
            if isinstance(item, dict):
                qid = item.get("questionId") or item.get("id") or item.get("qid")
                ans = item.get("studentAnswer") or item.get("answer") or ""
                if qid:
                    parsed_answers[qid] = ans
        answers = parsed_answers

    submit_uc = SubmitExaminationAttemptUseCase(attempt_repo, study_activity)
    submit_cmd = SubmitAttemptCommand(
        attempt_id=attempt_id,
        student_id=current_user.id,
        submit_reason=body.get("submitReason", "manual"),
        final_answers=answers if answers else None,
    )
    res = await submit_uc.execute(submit_cmd)
    result_attempt_number = res.attempt_number
    if is_practice:
        result_attempt_number = await _record_practice_submission(
            db, current_user, res, source, practice_key
        )

    return {
        "success": True,
        "attempt": {
            "id": res.id,
            "blockId": res.test_id,
            "testId": res.test_id,
            "status": res.status,
            "attemptNumber": res.attempt_number,
            "resultAttemptNumber": result_attempt_number,
            "correctCount": res.evaluation.raw_score,
            "score": res.evaluation.raw_score,
            "totalQuestions": res.evaluation.total_questions,
            "percentage": res.evaluation.percentage,
            "band": res.evaluation.band_score,
            "incorrectQuestionNumbers": [
                r.question_number for r in res.evaluation.results if not r.is_correct
            ],
            "submittedAt": res.submitted_at.isoformat() if res.submitted_at else None,
        },
        "evaluation": {
            "rawScore": res.evaluation.raw_score,
            "totalQuestions": res.evaluation.total_questions,
            "percentage": res.evaluation.percentage,
            "band": res.evaluation.band_score,
            "incorrectItems": [
                {
                    "questionNumber": r.question_number,
                    "studentAnswer": r.student_answer,
                    "acceptedAnswers": r.accepted_answers,
                }
                for r in res.evaluation.results
                if not r.is_correct
            ],
        },
    }


@legacy_listening_blocks_router.get("", status_code=status.HTTP_200_OK)
async def list_listening_blocks(
    question_family: str | None = Query(None, alias="questionFamily"),
    block_type: str | None = Query(None, alias="blockType"),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    db: AsyncDatabase = Depends(get_db),
    user: AuthenticatedUser | None = Depends(get_catalog_user),
):
    repo = PyMongoCatalogRepository(db)
    use_case = ListListeningBlocksUseCase(repo)
    result = await use_case.execute(
        question_family=question_family,
        block_type=block_type,
        page=page,
        limit=limit,
    )
    await _set_practice_progress(db, repo, user, "listening_block", result["blocks"])
    return result


# ==============================================================================
# READING CATALOG ENDPOINTS
# ==============================================================================


@legacy_reading_router.get("/full-tests", status_code=status.HTTP_200_OK)
async def list_full_reading_tests(
    status_filter: str | None = Query("published", alias="status"),
    db: AsyncDatabase = Depends(get_db),
    user: AuthenticatedUser | None = Depends(get_catalog_user),
):
    repo = PyMongoCatalogRepository(db)
    use_case = ListReadingTestsUseCase(repo)
    result = await use_case.execute(status=status_filter)
    await _set_practice_progress(db, repo, user, "reading_full", result["tests"])
    return result


@legacy_reading_router.get("/full-tests/{test_id}", status_code=status.HTTP_200_OK)
async def get_full_reading_test_by_id(
    test_id: str,
    status_filter: str | None = Query("published", alias="status"),
    db: AsyncDatabase = Depends(get_db),
    user: AuthenticatedUser | None = Depends(get_catalog_user),
):
    repo = PyMongoCatalogRepository(db)
    use_case = GetReadingTestDetailUseCase(repo)
    result = await use_case.execute(test_id=test_id, status=status_filter)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Reading test '{test_id}' not found.",
        )
    await _set_practice_progress(db, repo, user, "reading_full", [result["test"]])
    return result


@legacy_reading_router.post(
    "/full-tests/{test_id}/submit",
    status_code=status.HTTP_200_OK,
)
async def legacy_submit_full_reading_test(
    test_id: str,
    body: dict[str, Any],
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    """Legacy submission alias for full reading test attempts."""
    source = "reading_full"
    practice_key = ""
    is_practice = (
        current_user.role == "student"
        and body.get("attemptCategory") == "additional"
        and body.get("sourceType") == source
    )
    if is_practice:
        await _check_practice_submission(db, current_user, source, test_id, practice_key)

    attempt_repo = PyMongoExaminationAttemptRepository(db)
    content_repo = PyMongoContentRepository(db)
    study_activity = StudyActivityService(db)

    active = await attempt_repo.get_active_attempt(current_user.id, test_id)
    if not active:
        start_uc = StartExaminationAttemptUseCase(attempt_repo, content_repo)
        active_dto = await start_uc.execute(
            StartAttemptCommand(
                test_id=test_id,
                student_id=current_user.id,
                section=SectionType.READING,
                organization_id=current_user.organization_id,
            )
        )
        attempt_id = active_dto.id
    else:
        attempt_id = active.id

    answers = body.get("answers") or {}
    if not answers:
        # Support legacy frontend evaluation payload from StudentReadingFullPassagesPage.jsx
        eval_payload = body.get("evaluation") or {}
        raw_items: list[Any] = []
        if isinstance(eval_payload, dict):
            raw_items = eval_payload.get("answerItems") or []
            if not raw_items and "blockResults" in eval_payload:
                for b in eval_payload.get("blockResults", []):
                    if isinstance(b, dict):
                        raw_items.extend(b.get("answerItems", []))

        if not raw_items and "answerItems" in body:
            raw_items = body.get("answerItems") or []

        for item in raw_items:
            if isinstance(item, dict):
                qid = item.get("questionId") or item.get("id") or item.get("qid")
                qnum = item.get("questionNumber")
                ans = item.get("studentAnswer") or item.get("answer") or ""
                if qid:
                    answers[str(qid)] = str(ans)
                if qnum is not None:
                    answers[str(qnum)] = str(ans)
                    answers[f"q{qnum}"] = str(ans)

    submit_uc = SubmitExaminationAttemptUseCase(attempt_repo, study_activity)
    submit_cmd = SubmitAttemptCommand(
        attempt_id=attempt_id,
        student_id=current_user.id,
        submit_reason=body.get("submitReason", "manual"),
        final_answers=answers if answers else None,
    )
    res = await submit_uc.execute(submit_cmd)
    result_attempt_number = res.attempt_number
    if is_practice:
        result_attempt_number = await _record_practice_submission(
            db, current_user, res, source, practice_key
        )

    return {
        "success": True,
        "attempt": {
            "id": res.id,
            "testId": res.test_id,
            "status": res.status,
            "attemptNumber": res.attempt_number,
            "resultAttemptNumber": result_attempt_number,
            "correctCount": res.evaluation.raw_score,
            "score": res.evaluation.raw_score,
            "totalQuestions": res.evaluation.total_questions,
            "percentage": res.evaluation.percentage,
            "band": res.evaluation.band_score,
            "submittedAt": res.submitted_at.isoformat() if res.submitted_at else None,
        },
        "evaluation": {
            "rawScore": res.evaluation.raw_score,
            "totalQuestions": res.evaluation.total_questions,
            "percentage": res.evaluation.percentage,
            "band": res.evaluation.band_score,
            "incorrectItems": [
                {
                    "questionNumber": r.question_number,
                    "studentAnswer": r.student_answer,
                    "acceptedAnswers": r.accepted_answers,
                }
                for r in res.evaluation.results
                if not r.is_correct
            ],
        },
    }


@legacy_reading_router.get("/passages-with-blocks", status_code=status.HTTP_200_OK)
async def list_reading_passages_with_blocks(
    status_filter: str | None = Query("published", alias="status"),
    test_id: str | None = Query(None, alias="testId"),
    passage_id: str | None = Query(None, alias="passageId"),
    db: AsyncDatabase = Depends(get_db),
    user: AuthenticatedUser | None = Depends(get_catalog_user),
):
    repo = PyMongoCatalogRepository(db)
    use_case = ListReadingPassagesWithBlocksUseCase(repo)
    result = await use_case.execute(
        test_id=test_id,
        passage_id=passage_id,
        status=status_filter,
    )
    await _set_practice_progress(
        db, repo, user, "reading_passage", result["passages"], ref_field="passageId"
    )
    return result


@legacy_reading_router.get("/practice", status_code=status.HTTP_200_OK)
async def list_reading_practice_groups(
    status_filter: str | None = Query("published", alias="status"),
    question_family: str | None = Query(None, alias="questionFamily"),
    question_families: str | None = Query(None, alias="questionFamilies"),
    block_type: str | None = Query(None, alias="blockType"),
    block_types: str | None = Query(None, alias="blockTypes"),
    practice_key: str | None = Query(None, alias="practiceKey"),
    db: AsyncDatabase = Depends(get_db),
    user: AuthenticatedUser | None = Depends(get_catalog_user),
):
    families = list(set(_parse_csv(question_family) + _parse_csv(question_families)))
    types = list(set(_parse_csv(block_type) + _parse_csv(block_types)))

    repo = PyMongoCatalogRepository(db)
    use_case = ListReadingPracticeGroupsUseCase(repo)
    result = await use_case.execute(
        question_families=families,
        block_types=types,
        status=status_filter,
    )
    await _set_practice_progress(
        db,
        repo,
        user,
        "reading_question_family",
        result["groups"],
        ref_field="passageId",
        practice_key=practice_key,
        families=tuple(families),
    )
    return result
