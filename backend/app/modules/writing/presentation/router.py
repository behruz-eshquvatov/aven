import math

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import settings
from app.core.dependencies import (
    AuthenticatedUser,
    get_current_user,
    get_db,
    get_optional_user,
    require_roles,
)
from app.modules.assignments.public import AssignmentService
from app.modules.writing.application.dtos import (
    SubmitEssayCommand,
    TeacherReviewCommand,
)
from app.modules.writing.application.interfaces import IAIEvaluationProvider
from app.modules.writing.application.use_cases import (
    GetWritingAnalysisUseCase,
    ProcessEvaluationJobUseCase,
    RetryEvaluationJobUseCase,
    ReviewWritingEvaluationUseCase,
    SubmitWritingEssayUseCase,
)
from app.modules.writing.domain.entities import (
    SubmissionSource,
    WritingTaskType,
)
from app.modules.writing.domain.exceptions import (
    EvaluationAlreadyCompletedException,
    EvaluationJobNotFoundException,
    InvalidSubmissionException,
    TeacherReviewForbiddenException,
    WritingDomainException,
    WritingEvaluationResultNotFoundException,
    WritingSubmissionNotFoundException,
)
from app.modules.writing.infrastructure.catalog_repository import (
    PyMongoWritingCatalogRepository,
)
from app.modules.writing.infrastructure.evaluators.mock_evaluator import (
    MockWritingEvaluator,
)
from app.modules.writing.infrastructure.evaluators.task2_scorer import Task2Scorer
from app.modules.writing.infrastructure.job_dispatcher import (
    ImmediateEvaluationJobDispatcher,
)
from app.modules.writing.infrastructure.repositories import (
    PyMongoEvaluationJobRepository,
    PyMongoTeacherReviewRepository,
    PyMongoWritingEvaluationResultRepository,
    PyMongoWritingSubmissionRepository,
)
from app.modules.writing.presentation.requests import (
    SubmitWritingAnalysisRequest,
    TeacherReviewRequest,
)
from app.modules.writing.presentation.responses import (
    CatalogPagination,
    TeacherReviewEnvelopeResponse,
    WritingAnalysisEnvelopeResponse,
    WritingTask1CatalogListResponse,
    WritingTask2CatalogListResponse,
)

router = APIRouter(tags=["Writing Evaluation & Tasks"])


def get_eval_provider() -> IAIEvaluationProvider:
    """Resolve and validate the configured AI evaluation provider."""
    provider_name = settings.WRITING_EVALUATOR_PROVIDER.strip().lower()
    if provider_name == "mock":
        if settings.ENVIRONMENT == "production" and not settings.ALLOW_MOCK_EVALUATION:
            raise RuntimeError(
                "MockWritingEvaluator is prohibited in production without ALLOW_MOCK_EVALUATION=true."
            )
        provider = MockWritingEvaluator()
        scorer_url = settings.WRITING_TASK2_SCORER_URL.strip()
        if scorer_url:
            return Task2Scorer(scorer_url, provider)
        return provider
    raise ValueError(
        f"Unsupported or unconfigured WRITING_EVALUATOR_PROVIDER: '{settings.WRITING_EVALUATOR_PROVIDER}'. "
        f"Must be explicitly implemented before enabling in {settings.ENVIRONMENT}."
    )


def _get_services(db: AsyncDatabase, provider: IAIEvaluationProvider | None = None):
    sub_repo = PyMongoWritingSubmissionRepository(db)
    job_repo = PyMongoEvaluationJobRepository(db)
    res_repo = PyMongoWritingEvaluationResultRepository(db)
    rev_repo = PyMongoTeacherReviewRepository(db)
    cat_repo = PyMongoWritingCatalogRepository(db)

    eval_provider = provider if provider is not None else get_eval_provider()

    process_uc = ProcessEvaluationJobUseCase(sub_repo, job_repo, res_repo, eval_provider)
    dispatcher = ImmediateEvaluationJobDispatcher(process_uc)
    submit_uc = SubmitWritingEssayUseCase(sub_repo, job_repo, dispatcher)
    get_analysis_uc = GetWritingAnalysisUseCase(sub_repo, job_repo, res_repo, rev_repo)
    review_uc = ReviewWritingEvaluationUseCase(sub_repo, res_repo, rev_repo)
    retry_uc = RetryEvaluationJobUseCase(job_repo, sub_repo, dispatcher)

    return (
        sub_repo,
        job_repo,
        res_repo,
        rev_repo,
        cat_repo,
        submit_uc,
        get_analysis_uc,
        review_uc,
        retry_uc,
    )


# ---------------------------------------------------------------------------
# Task 1 & Task 2 Essay Submission & Analyses Endpoints (Frontend Compatible)
# ---------------------------------------------------------------------------


async def _handle_submit_essay(
    req: SubmitWritingAnalysisRequest,
    default_task_type: WritingTaskType,
    current_user: AuthenticatedUser,
    db: AsyncDatabase,
) -> WritingAnalysisEnvelopeResponse:
    _, _, _, _, catalog, submit_uc, get_analysis_uc, _, _ = _get_services(db)

    task_type = default_task_type
    if req.task_type:
        try:
            task_type = WritingTaskType(req.task_type)
        except ValueError:
            task_type = default_task_type

    if current_user.role == "student" and req.attempt_category == "additional":
        task_number = 2 if task_type == WritingTaskType.TASK_2 else 1
        source = f"writing_task{task_number}_extra"
        if req.source_type == source:
            task_ref = req.set_id.strip()
            refs = await catalog.list_additional_task_refs(task_number, task_ref)
            statuses = await AssignmentService.get_practice_statuses(
                db, current_user.id, f"writing_task{task_number}", source, refs
            )
            if statuses.get(task_ref, "locked") == "locked":
                raise HTTPException(
                    status_code=403, detail="Complete the previous practice task first."
                )

    try:
        source = SubmissionSource(req.source)
    except ValueError:
        source = SubmissionSource.MANUAL

    idempotency_key = req.idempotency_key or req.session_id or req.exam_session_id

    cmd = SubmitEssayCommand(
        student_id=current_user.id,
        student_email=current_user.email,
        organization_id=current_user.organization_id,
        task_type=task_type,
        task_ref_id=req.set_id,
        question=req.question or req.question_topic,
        question_topic=req.question_topic or req.question,
        question_meta=req.question_meta,
        visual_asset=req.visual_asset,
        essay_text=req.essay_text,
        duration_seconds=req.duration_seconds,
        remaining_seconds_at_submit=req.remaining_seconds_at_submit,
        time_spent_seconds=req.time_spent_seconds,
        source=source,
        attempt_category=req.attempt_category,
        source_type=req.source_type,
        idempotency_key=idempotency_key,
    )

    try:
        submission, job = await submit_uc.execute(cmd)
    except InvalidSubmissionException as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=exc.message) from exc

    analysis_dto = await get_analysis_uc.execute(
        analysis_id=submission.id,
        requester_user_id=current_user.id,
        requester_role=current_user.role,
        organization_id=current_user.organization_id,
    )

    return WritingAnalysisEnvelopeResponse(
        analysis=analysis_dto,
        message=f"{task_type.value.replace('_', ' ').title()} evaluated successfully.",
    )


@router.post(
    "/writing-task1/analyses",
    response_model=WritingAnalysisEnvelopeResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit Writing Task 1 essay for evaluation",
)
async def submit_writing_task1_analysis(
    payload: SubmitWritingAnalysisRequest,
    current_user: AuthenticatedUser = Depends(require_roles("student")),
    db: AsyncDatabase = Depends(get_db),
):
    return await _handle_submit_essay(payload, WritingTaskType.TASK_1, current_user, db)


@router.get(
    "/writing-task1/analyses/{analysis_id}",
    response_model=WritingAnalysisEnvelopeResponse,
    summary="Get Writing Task 1 analysis by ID",
)
async def get_writing_task1_analysis(
    analysis_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    _, _, _, _, _, _, get_analysis_uc, _, _ = _get_services(db)
    try:
        dto = await get_analysis_uc.execute(
            analysis_id=analysis_id,
            requester_user_id=current_user.id,
            requester_role=current_user.role,
            organization_id=current_user.organization_id,
        )
        return WritingAnalysisEnvelopeResponse(analysis=dto)
    except WritingSubmissionNotFoundException as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=exc.message) from exc
    except WritingDomainException as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=exc.message) from exc


@router.post(
    "/writing-task2/analyses",
    response_model=WritingAnalysisEnvelopeResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit Writing Task 2 essay for evaluation",
)
async def submit_writing_task2_analysis(
    payload: SubmitWritingAnalysisRequest,
    current_user: AuthenticatedUser = Depends(require_roles("student")),
    db: AsyncDatabase = Depends(get_db),
):
    return await _handle_submit_essay(payload, WritingTaskType.TASK_2, current_user, db)


@router.get(
    "/writing-task2/analyses/{analysis_id}",
    response_model=WritingAnalysisEnvelopeResponse,
    summary="Get Writing Task 2 analysis by ID",
)
async def get_writing_task2_analysis(
    analysis_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    _, _, _, _, _, _, get_analysis_uc, _, _ = _get_services(db)
    try:
        dto = await get_analysis_uc.execute(
            analysis_id=analysis_id,
            requester_user_id=current_user.id,
            requester_role=current_user.role,
            organization_id=current_user.organization_id,
        )
        return WritingAnalysisEnvelopeResponse(analysis=dto)
    except WritingSubmissionNotFoundException as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=exc.message) from exc
    except WritingDomainException as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=exc.message) from exc


# Legacy alias route for Task 2 opinion essays
@router.post(
    "/writing-task2-opinion/analyses",
    response_model=WritingAnalysisEnvelopeResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit Writing Task 2 Opinion essay (Legacy Alias)",
)
async def submit_writing_task2_opinion_analysis(
    payload: SubmitWritingAnalysisRequest,
    current_user: AuthenticatedUser = Depends(require_roles("student")),
    db: AsyncDatabase = Depends(get_db),
):
    return await _handle_submit_essay(payload, WritingTaskType.TASK_2, current_user, db)


@router.get(
    "/writing-task2-opinion/analyses/{analysis_id}",
    response_model=WritingAnalysisEnvelopeResponse,
    summary="Get Writing Task 2 Opinion analysis (Legacy Alias)",
)
async def get_writing_task2_opinion_analysis(
    analysis_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    return await get_writing_task2_analysis(analysis_id, current_user, db)


# ---------------------------------------------------------------------------
# Catalog & Visual Media Delivery Endpoints
# ---------------------------------------------------------------------------


async def _set_writing_progress(
    db: AsyncDatabase,
    catalog: PyMongoWritingCatalogRepository,
    user: AuthenticatedUser | None,
    task_number: int,
    items: list[dict],
) -> None:
    if not user or user.role != "student":
        return
    category_field = "visualType" if task_number == 1 else "essayType"
    statuses: dict[str, str] = {}
    categories = set()
    task_type = f"writing_task{task_number}"
    for item in items:
        category = item.get(category_field)
        if category not in categories:
            categories.add(category)
            refs = await catalog.list_additional_task_refs(task_number, item["_id"])
            statuses.update(
                await AssignmentService.get_practice_statuses(
                    db, user.id, task_type, f"{task_type}_extra", refs
                )
            )
    for item in items:
        item["progressStatus"] = statuses.get(item["_id"], "locked")


@router.get(
    "/writing-task1/items",
    response_model=WritingTask1CatalogListResponse,
    summary="List published Writing Task 1 prompt items",
)
async def list_writing_task1_items(
    visualType: str | None = Query(default=None),
    status_param: str = Query(default="published", alias="status"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncDatabase = Depends(get_db),
    user: AuthenticatedUser | None = Depends(get_optional_user),
):
    _, _, _, _, cat_repo, _, _, _, _ = _get_services(db)
    skip = (page - 1) * limit
    items, total = await cat_repo.list_task1_items(
        visual_type=visualType, status=status_param, limit=limit, skip=skip
    )
    await _set_writing_progress(db, cat_repo, user, 1, items)
    total_pages = math.ceil(total / limit) if limit else 1
    safe_page = min(page, total_pages) if total_pages > 0 else 1
    pagination = CatalogPagination(
        total=total,
        page=safe_page,
        limit=limit,
        totalPages=total_pages,
        hasPrevPage=safe_page > 1,
        hasNextPage=safe_page < total_pages,
    )
    return WritingTask1CatalogListResponse(
        items=items,
        total=total,
        count=len(items),
        page=safe_page,
        limit=limit,
        pagination=pagination,
        filters={"status": status_param, "visualType": visualType or "all"},
    )


@router.get(
    "/writing-task1/items/{item_id}",
    summary="Get single Writing Task 1 prompt item",
)
async def get_writing_task1_item(
    item_id: str,
    db: AsyncDatabase = Depends(get_db),
    user: AuthenticatedUser | None = Depends(get_optional_user),
):
    safe_id = item_id.strip()
    if not safe_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Writing Task 1 item id is required.",
        )
    _, _, _, _, cat_repo, _, _, _, _ = _get_services(db)
    item = await cat_repo.get_task1_item_by_id(safe_id)
    if not item:
        if not ObjectId.is_valid(safe_id):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Writing Task 1 item id '{safe_id}' is invalid.",
            )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Writing Task 1 item '{safe_id}' not found.",
        )
    await _set_writing_progress(db, cat_repo, user, 1, [item])
    return {"item": item}


@router.get(
    "/writing-task1/visuals/{image_id}",
    summary="Stream Writing Task 1 visual image binary",
)
async def stream_writing_task1_visual(
    image_id: str,
    db: AsyncDatabase = Depends(get_db),
):
    _, _, _, _, cat_repo, _, _, _, _ = _get_services(db)
    result = await cat_repo.get_task1_visual_by_id(image_id)
    if not result:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Visual image not found.")

    image_bytes, mime_type = result
    return Response(
        content=image_bytes,
        media_type=mime_type,
        headers={"Cache-Control": "public, max-age=86400"},
    )


@router.get(
    "/writing-task2/items",
    response_model=WritingTask2CatalogListResponse,
    summary="List published Writing Task 2 prompt items",
)
async def list_writing_task2_items(
    essayType: str | None = Query(default=None),
    status_param: str = Query(default="published", alias="status"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncDatabase = Depends(get_db),
    user: AuthenticatedUser | None = Depends(get_optional_user),
):
    _, _, _, _, cat_repo, _, _, _, _ = _get_services(db)
    skip = (page - 1) * limit
    items, total = await cat_repo.list_task2_items(
        essay_type=essayType, status=status_param, limit=limit, skip=skip
    )
    await _set_writing_progress(db, cat_repo, user, 2, items)
    total_pages = math.ceil(total / limit) if limit else 1
    safe_page = min(page, total_pages) if total_pages > 0 else 1
    pagination = CatalogPagination(
        total=total,
        page=safe_page,
        limit=limit,
        totalPages=total_pages,
        hasPrevPage=safe_page > 1,
        hasNextPage=safe_page < total_pages,
    )
    return WritingTask2CatalogListResponse(
        items=items,
        total=total,
        count=len(items),
        page=safe_page,
        limit=limit,
        pagination=pagination,
        filters={"status": status_param, "essayType": essayType or "all"},
    )


@router.get(
    "/writing-task2/items/{item_id}",
    summary="Get single Writing Task 2 prompt item",
)
async def get_writing_task2_item(
    item_id: str,
    db: AsyncDatabase = Depends(get_db),
    user: AuthenticatedUser | None = Depends(get_optional_user),
):
    safe_id = item_id.strip()
    if not safe_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Writing Task 2 item id is required.",
        )
    _, _, _, _, cat_repo, _, _, _, _ = _get_services(db)
    item = await cat_repo.get_task2_item_by_id(safe_id)
    if not item:
        if not ObjectId.is_valid(safe_id):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Writing Task 2 item id '{safe_id}' is invalid.",
            )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Writing Task 2 item '{safe_id}' not found.",
        )
    await _set_writing_progress(db, cat_repo, user, 2, [item])
    return {"item": item}


@router.get(
    "/writing-task2-opinion/",
    summary="List Writing Task 2 opinion essays",
)
async def list_writing_task2_opinions(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncDatabase = Depends(get_db),
):
    _, _, _, _, cat_repo, _, _, _, _ = _get_services(db)
    skip = (page - 1) * limit
    items, total = await cat_repo.list_task2_opinions(limit=limit, skip=skip)
    total_pages = math.ceil(total / limit) if limit else 1
    safe_page = min(page, total_pages) if total_pages > 0 else 1
    pagination = {
        "total": total,
        "page": safe_page,
        "limit": limit,
        "totalPages": total_pages,
        "hasPrevPage": safe_page > 1,
        "hasNextPage": safe_page < total_pages,
    }
    return {
        "count": len(items),
        "prompts": items,
        "items": items,
        "total": total,
        "page": safe_page,
        "limit": limit,
        "pagination": pagination,
    }


@router.get(
    "/writing-task2-opinion/structure",
    summary="Get Writing Task 2 essay structure guide",
)
async def get_writing_task2_opinion_structure(
    db: AsyncDatabase = Depends(get_db),
):
    _, _, _, _, cat_repo, _, _, _, _ = _get_services(db)
    return cat_repo.get_task2_opinion_structure()


@router.get(
    "/writing-task2-opinion/{essay_id}",
    summary="Get Writing Task 2 opinion essay by ID",
)
async def get_writing_task2_opinion_by_id(
    essay_id: str,
    db: AsyncDatabase = Depends(get_db),
):
    safe_id = essay_id.strip()
    if not safe_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Writing Task 2 opinion essay id is required.",
        )
    _, _, _, _, cat_repo, _, _, _, _ = _get_services(db)
    item = await cat_repo.get_task2_opinion_by_id(safe_id)
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Prompt not found for essayId '{safe_id}'",
        )
    return {
        "prompt": item,
        "item": item,
    }


# ---------------------------------------------------------------------------
# Phase 6.0 Teacher Review, Override, and Job Retry Endpoints
# ---------------------------------------------------------------------------


@router.post(
    "/writing/submissions/{submission_id}/review",
    response_model=TeacherReviewEnvelopeResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit teacher review or band override",
)
async def review_writing_submission(
    submission_id: str,
    payload: TeacherReviewRequest,
    current_user: AuthenticatedUser = Depends(require_roles("teacher", "admin", "platform_admin")),
    db: AsyncDatabase = Depends(get_db),
):
    _, _, _, _, _, _, _, review_uc, _ = _get_services(db)

    cmd = TeacherReviewCommand(
        submission_id=submission_id,
        teacher_id=current_user.id,
        teacher_email=current_user.email,
        reviewer_role=current_user.role,
        organization_id=current_user.organization_id,
        overall_band_override=payload.overall_band_override,
        criteria_overrides=payload.criteria_overrides,
        feedback=payload.feedback,
    )

    try:
        dto = await review_uc.execute(cmd)
        return TeacherReviewEnvelopeResponse(review=dto)
    except WritingSubmissionNotFoundException as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=exc.message) from exc
    except WritingEvaluationResultNotFoundException as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=exc.message) from exc
    except TeacherReviewForbiddenException as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=exc.message) from exc
    except InvalidSubmissionException as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=exc.message
        ) from exc


@router.post(
    "/writing/evaluations/{job_id}/retry",
    summary="Retry a failed writing evaluation job",
)
async def retry_writing_evaluation(
    job_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
):
    _, _, _, _, _, _, _, _, retry_uc = _get_services(db)
    try:
        updated_job = await retry_uc.execute(
            job_id=job_id,
            requester_user_id=current_user.id,
            requester_role=current_user.role,
            organization_id=current_user.organization_id,
        )
        return {
            "message": "Evaluation job retried successfully.",
            "jobId": updated_job.id,
            "status": updated_job.status.value,
            "attemptCount": updated_job.attempt_count,
        }
    except EvaluationJobNotFoundException as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=exc.message) from exc
    except EvaluationAlreadyCompletedException as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=exc.message) from exc
    except WritingDomainException as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=exc.message) from exc


async def init_writing_module(db: AsyncDatabase) -> None:
    """
    Initialize critical Writing module indexes, recover stale jobs, and validate provider.
    Critical index creation fails fast to prevent running in an unsafe state.
    """
    import logging

    logger = logging.getLogger(__name__)

    # Validate evaluator provider configuration upfront
    get_eval_provider()

    sub_repo = PyMongoWritingSubmissionRepository(db)
    job_repo = PyMongoEvaluationJobRepository(db)
    res_repo = PyMongoWritingEvaluationResultRepository(db)
    rev_repo = PyMongoTeacherReviewRepository(db)

    # Critical index creation must succeed
    try:
        await sub_repo.ensure_indexes()
        await job_repo.ensure_indexes()
        await res_repo.ensure_indexes()
        await rev_repo.ensure_indexes()
    except Exception as exc:
        logger.critical("FATAL: Failed to initialize critical Writing indexes: %s", exc)
        raise RuntimeError(f"Writing module critical index initialization failed: {exc}") from exc

    # Recover stale in-flight jobs from previous server crashes
    try:
        reclaimed = await job_repo.reclaim_stale_jobs(
            stale_timeout_seconds=settings.WRITING_JOB_LOCK_TIMEOUT_SECONDS
        )
        if reclaimed:
            logger.info(
                "Writing module startup: Reclaimed %d stale evaluation jobs", len(reclaimed)
            )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Writing module startup: Error reclaiming stale jobs: %s", exc)

    # Recover completed jobs with missing results left behind by previous crashes
    try:
        from app.modules.writing.application.use_cases import (
            ReconcileMissingEvaluationResultsUseCase,
        )

        recon_missing_uc = ReconcileMissingEvaluationResultsUseCase(job_repo, res_repo)
        repaired = await recon_missing_uc.execute(older_than_seconds=0, limit=50)
        if repaired:
            logger.info(
                "Writing module startup: Repaired %d completed jobs with missing result projections",
                repaired,
            )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Writing module startup: Error repairing missing results: %s", exc)
