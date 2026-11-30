import asyncio
import hashlib
import uuid
from datetime import UTC, datetime
from typing import Any

from app.core.config import settings
from app.core.logging import logger
from app.modules.writing.application.dtos import (
    EvaluationRequestDTO,
    EvaluationResponseDTO,
    SubmitEssayCommand,
    TeacherReviewCommand,
    TeacherReviewDTO,
    WritingAnalysisResponseDTO,
)
from app.modules.writing.application.interfaces import (
    IAIEvaluationProvider,
    IEvaluationJobDispatcher,
    IEvaluationJobRepository,
    ITeacherReviewRepository,
    IWritingEvaluationResultRepository,
    IWritingSubmissionRepository,
)
from app.modules.writing.domain.entities import (
    EvaluationJob,
    EvaluationJobStatus,
    ExamModule,
    TeacherReview,
    WritingEvaluationResult,
    WritingSubmission,
    WritingTaskType,
)
from app.modules.writing.domain.exceptions import (
    EvaluationAlreadyCompletedException,
    EvaluationJobLeaseLostException,
    EvaluationJobNotFoundException,
    EvaluationJobTimeoutException,
    EvaluatorProviderException,
    InvalidEvaluatorResponseException,
    InvalidSubmissionException,
    TeacherReviewForbiddenException,
    WritingDomainException,
    WritingEvaluationResultNotFoundException,
    WritingSubmissionNotFoundException,
)
from app.modules.writing.domain.sanitization import count_words, normalize_text
from app.modules.writing.domain.scoring import (
    calculate_writing_task_band,
    is_valid_ielts_band,
)


class SubmitWritingEssayUseCase:
    """Orchestrates essay validation, immutable snapshot creation, and evaluation job scheduling."""

    def __init__(
        self,
        submission_repo: IWritingSubmissionRepository,
        job_repo: IEvaluationJobRepository,
        dispatcher: IEvaluationJobDispatcher,
    ):
        self.submission_repo = submission_repo
        self.job_repo = job_repo
        self.dispatcher = dispatcher

    async def execute(self, cmd: SubmitEssayCommand) -> tuple[WritingSubmission, EvaluationJob]:
        clean_essay = cmd.essay_text.strip()
        if not clean_essay:
            raise InvalidSubmissionException("Essay text is required and cannot be empty.")

        clean_question = normalize_text(cmd.question or cmd.question_topic, max_length=2000)
        if not clean_question:
            raise InvalidSubmissionException("Question prompt or topic is required.")

        word_count = count_words(clean_essay)
        now = datetime.now(UTC)

        # Count previous attempts by this student for this specific task
        attempt_number = (
            await self.submission_repo.count_attempts(cmd.student_id, cmd.task_ref_id) + 1
        )

        # Derive request-level idempotency key
        if cmd.idempotency_key:
            idempotency_key = cmd.idempotency_key.strip()
        else:
            # Operation identity derived from client submission content and timestamp seed
            content_hash = hashlib.sha256(clean_essay.encode("utf-8")).hexdigest()[:16]
            idempotency_key = f"auto:{cmd.student_id}:{cmd.task_ref_id}:{content_hash}:{now.strftime('%Y%m%d%H%M%S%f')}"

        # Check for existing evaluation job with same idempotency key
        existing_job = await self.job_repo.get_by_idempotency_key(idempotency_key)
        if existing_job:
            existing_sub = await self.submission_repo.get_by_id(existing_job.submission_id)
            if existing_sub:
                return existing_sub, existing_job

        # Concurrency-safe attempt allocation loop with collision retry
        saved_submission: WritingSubmission | None = None
        max_attempt_retries = 5
        for retry_idx in range(max_attempt_retries):
            current_attempts = await self.submission_repo.count_attempts(
                cmd.student_id, cmd.task_ref_id
            )
            attempt_number = current_attempts + 1

            submission_id = f"sub_{uuid.uuid4().hex[:16]}"
            submission = WritingSubmission(
                id=submission_id,
                student_id=cmd.student_id,
                student_email=cmd.student_email,
                organization_id=cmd.organization_id,
                task_type=cmd.task_type,
                task_ref_id=cmd.task_ref_id,
                task_label=cmd.task_label or clean_question[:120],
                question=clean_question,
                question_topic=normalize_text(
                    cmd.question_topic or clean_question, max_length=2000
                ),
                question_meta=cmd.question_meta,
                visual_asset=cmd.visual_asset,
                essay_text=clean_essay,
                words_count=word_count,
                duration_seconds=cmd.duration_seconds,
                remaining_seconds_at_submit=cmd.remaining_seconds_at_submit,
                time_spent_seconds=cmd.time_spent_seconds,
                source=cmd.source,
                attempt_category=cmd.attempt_category,
                source_type=cmd.source_type,
                attempt_number=attempt_number,
                submitted_at=now,
                created_at=now,
                updated_at=now,
            )

            try:
                saved_submission = await self.submission_repo.create(submission)
                break
            except Exception as exc:
                # If collision on (student_id, task_ref_id, attempt_number), retry with updated count
                if "student_task_attempt_unique_idx" in str(exc) or "E11000" in str(exc):
                    if retry_idx == max_attempt_retries - 1:
                        raise WritingDomainException(
                            "Concurrent attempt allocation limit exceeded. Please retry."
                        ) from exc
                    continue
                raise

        if not saved_submission:
            raise WritingDomainException("Failed to allocate submission attempt.")

        job_id = f"job_{uuid.uuid4().hex[:16]}"
        job = EvaluationJob(
            id=job_id,
            submission_id=saved_submission.id,
            student_id=cmd.student_id,
            organization_id=cmd.organization_id,
            status=EvaluationJobStatus.PENDING,
            attempt_count=0,
            max_attempts=3,
            idempotency_key=idempotency_key,
            created_at=now,
            updated_at=now,
        )

        try:
            saved_job = await self.job_repo.create(job)
        except Exception:
            # Handle duplicate idempotency key race: delete unlinked orphaned submission
            await self.submission_repo.delete_by_id(saved_submission.id)
            existing_job = await self.job_repo.get_by_idempotency_key(idempotency_key)
            if existing_job:
                existing_sub = await self.submission_repo.get_by_id(existing_job.submission_id)
                if existing_sub:
                    return existing_sub, existing_job
            raise

        # Dispatch asynchronous evaluation
        await self.dispatcher.dispatch(saved_job, saved_submission)

        return saved_submission, saved_job


class ProcessEvaluationJobUseCase:
    """Executes evaluation via the abstract AI provider and calculates authoritative band scores."""

    def __init__(
        self,
        submission_repo: IWritingSubmissionRepository,
        job_repo: IEvaluationJobRepository,
        result_repo: IWritingEvaluationResultRepository,
        provider: IAIEvaluationProvider,
    ):
        self.submission_repo = submission_repo
        self.job_repo = job_repo
        self.result_repo = result_repo
        self.provider = provider

    async def execute(self, job_id: str, worker_id: str = "") -> WritingEvaluationResult:
        w_id = worker_id or f"worker_{uuid.uuid4().hex[:8]}"

        # Atomically claim the job for this worker using find_one_and_update
        job = await self.job_repo.claim_job(job_id, worker_id=w_id, lock_timeout_seconds=300)
        if not job:
            current_job = await self.job_repo.get_by_id(job_id)
            if not current_job:
                raise EvaluationJobNotFoundException(f"Evaluation job '{job_id}' not found.")

            if current_job.status == EvaluationJobStatus.COMPLETED:
                existing_result = await self.result_repo.get_by_job_id(job_id)
                if existing_result:
                    return existing_result
                raise EvaluationAlreadyCompletedException(
                    f"Job '{job_id}' is marked completed but result record is missing."
                )

            if current_job.status == EvaluationJobStatus.PROCESSING:
                existing_result = await self.result_repo.get_by_job_id(job_id)
                if existing_result:
                    return existing_result
                raise EvaluationAlreadyCompletedException(
                    f"Job '{job_id}' is actively being processed by another worker lease."
                )

            raise EvaluationJobNotFoundException(
                f"Evaluation job '{job_id}' could not be claimed (status: {current_job.status.value})."
            )

        submission = await self.submission_repo.get_by_id(job.submission_id)
        if not submission:
            raise WritingSubmissionNotFoundException(
                f"Submission '{job.submission_id}' for job '{job_id}' not found."
            )

        req_dto = EvaluationRequestDTO(
            evaluation_job_id=job.id,
            submission_id=submission.id,
            task_type=submission.task_type,
            exam_module=ExamModule.ACADEMIC,
            essay_text=submission.essay_text,
            word_count=submission.words_count,
            question_prompt=submission.question,
            task_instruction=submission.question_meta[0] if submission.question_meta else "",
            visual_asset=submission.visual_asset,
        )

        heartbeat_stop = asyncio.Event()
        heartbeat_lost = asyncio.Event()

        async def _heartbeat_loop():
            # Periodically renew lease while provider.evaluate() is actively running
            interval = settings.WRITING_EVALUATION_HEARTBEAT_INTERVAL_SECONDS
            while not heartbeat_stop.is_set():
                try:
                    await asyncio.wait_for(heartbeat_stop.wait(), timeout=interval)
                    break
                except TimeoutError:
                    if job.lease_token:
                        renewed = await self.job_repo.renew_lease(
                            job.id,
                            lease_token=job.lease_token,
                            extension_seconds=settings.WRITING_JOB_LOCK_TIMEOUT_SECONDS,
                        )
                        if not renewed:
                            heartbeat_lost.set()
                            break

        heartbeat_task = asyncio.create_task(_heartbeat_loop())

        try:
            # Enforce provider timeout so stalled AI network calls do not block indefinitely
            timeout = settings.WRITING_EVALUATION_PROVIDER_TIMEOUT_SECONDS
            ai_response: EvaluationResponseDTO = await asyncio.wait_for(
                self.provider.evaluate(req_dto), timeout=timeout
            )
        except TimeoutError as exc:
            heartbeat_stop.set()
            await heartbeat_task
            job.mark_failed(f"AI evaluation timed out after {timeout} seconds.")
            if job.lease_token:
                await self.job_repo.update_with_fencing(job, expected_lease_token=job.lease_token)
            else:
                await self.job_repo.update(job)
            raise EvaluationJobTimeoutException(
                f"Evaluation job '{job_id}' timed out after {timeout} seconds."
            ) from exc
        except Exception as exc:
            heartbeat_stop.set()
            await heartbeat_task
            job.mark_failed(str(exc))
            if job.lease_token:
                await self.job_repo.update_with_fencing(job, expected_lease_token=job.lease_token)
            else:
                await self.job_repo.update(job)
            raise EvaluatorProviderException(f"AI evaluation provider failed: {exc}") from exc
        finally:
            heartbeat_stop.set()
            try:
                await heartbeat_task
            except Exception:
                pass

        # F-11: Check if lease was lost during the evaluation call
        if heartbeat_lost.is_set():
            raise EvaluationJobLeaseLostException(
                f"Job '{job.id}' lease expired or was lost during provider evaluation call."
            )

        # Calculate authoritative IELTS Band Score from criterion scores
        try:
            authoritative_band = calculate_writing_task_band(
                ai_response.criteria_scores, submission.task_type
            )
        except InvalidEvaluatorResponseException as exc:
            job.mark_failed(f"Invalid criteria scores: {exc.message}")
            if job.lease_token:
                await self.job_repo.update_with_fencing(job, expected_lease_token=job.lease_token)
            else:
                await self.job_repo.update(job)
            raise

        result_id = f"eval_{uuid.uuid4().hex[:16]}"
        now = datetime.now(UTC)

        result = WritingEvaluationResult(
            id=result_id,
            submission_id=submission.id,
            job_id=job.id,
            student_id=submission.student_id,
            organization_id=submission.organization_id,
            task_type=submission.task_type,
            model_name=ai_response.model_name,
            model_version=ai_response.model_version,
            provider_name=ai_response.provider_name,
            rubric_version="2026.1",
            lease_version=job.lease_version,
            overall_band=authoritative_band,
            criteria_scores=ai_response.criteria_scores,
            criteria_feedback=ai_response.criteria_feedback,
            summary=ai_response.summary,
            strengths=ai_response.strengths,
            weaknesses=ai_response.weaknesses,
            suggestions=ai_response.suggestions,
            diagnosis=ai_response.diagnosis,
            detections=ai_response.detections,
            raw_provider_payload=ai_response.raw_provider_payload,
            evaluated_at=now,
            created_at=now,
            updated_at=now,
        )

        # F-10 & Durable Recovery Source: Atomically mark job COMPLETED with result_id
        # and store durable_result_payload using lease fencing.
        # This makes the job record both the authoritative gatekeeper and a durable recovery source.
        job.model_name = ai_response.model_name
        job.provider_name = ai_response.provider_name
        job.mark_completed(evaluation_result_id=result_id)
        job.durable_result_payload = result.model_dump(mode="json")

        if job.lease_token:
            updated = await self.job_repo.update_with_fencing(
                job, expected_lease_token=job.lease_token
            )
            if not updated:
                raise EvaluationJobLeaseLostException(
                    f"Job '{job.id}' lease token was lost or superseded before result publication."
                )
        else:
            await self.job_repo.update(job)

        # Once job is authoritatively fenced and committed, persist evaluation result projection
        saved_result = await self.result_repo.create(result)
        return saved_result


class GetWritingAnalysisUseCase:
    """Retrieves submission snapshot and evaluation result, formatted for frontend compatibility."""

    def __init__(
        self,
        submission_repo: IWritingSubmissionRepository,
        job_repo: IEvaluationJobRepository,
        result_repo: IWritingEvaluationResultRepository,
        teacher_review_repo: ITeacherReviewRepository,
    ):
        self.submission_repo = submission_repo
        self.job_repo = job_repo
        self.result_repo = result_repo
        self.teacher_review_repo = teacher_review_repo

    async def execute(
        self,
        analysis_id: str,
        requester_user_id: str,
        requester_role: str,
        organization_id: str | None = None,
    ) -> WritingAnalysisResponseDTO:
        # Search by submission ID, result ID, or job ID
        submission = await self.submission_repo.get_by_id(analysis_id)
        result: WritingEvaluationResult | None = None
        job: EvaluationJob | None = None

        if submission:
            job = await self.job_repo.get_by_submission_id(submission.id)
            if job and job.evaluation_result_id:
                result = await self.result_repo.get_by_id(job.evaluation_result_id)
            else:
                result = await self.result_repo.get_by_submission_id(submission.id)
        else:
            result = await self.result_repo.get_by_id(analysis_id)
            if result:
                submission = await self.submission_repo.get_by_id(result.submission_id)
                job = await self.job_repo.get_by_id(result.job_id)
            else:
                job = await self.job_repo.get_by_id(analysis_id)
                if job:
                    submission = await self.submission_repo.get_by_id(job.submission_id)
                    if job.evaluation_result_id:
                        result = await self.result_repo.get_by_id(job.evaluation_result_id)
                    else:
                        result = await self.result_repo.get_by_submission_id(job.submission_id)

        if not submission:
            raise WritingSubmissionNotFoundException(f"Writing analysis '{analysis_id}' not found.")

        # F-14: Enforce exact job-result-submission relationships
        if result:
            # Result must match submission
            if result.submission_id != submission.id:
                result = None
            # Result must match student ownership
            elif result.student_id != submission.student_id:
                result = None
            # Result must match organization tenancy
            elif (
                submission.organization_id and result.organization_id != submission.organization_id
            ):
                result = None
            # Authoritative result ID must match completed job's evaluation_result_id
            elif job and job.status == EvaluationJobStatus.COMPLETED and job.evaluation_result_id:
                if result.id != job.evaluation_result_id:
                    result = None

        # Authorization checks:
        # Students may only access their own submissions
        if requester_role == "student" and submission.student_id != requester_user_id:
            raise WritingDomainException("Access denied to this writing analysis.")

        # Teachers and Admins must respect organization tenancy
        if requester_role in ("teacher", "admin") and organization_id:
            if submission.organization_id and submission.organization_id != organization_id:
                raise WritingDomainException(
                    "Access denied: submission belongs to another organization."
                )

        status = (
            job.status.value
            if job
            else (
                EvaluationJobStatus.COMPLETED.value if result else EvaluationJobStatus.PENDING.value
            )
        )
        failure_reason = job.error_message if job and job.error_message else ""

        # F-10: Only treat evaluation result as authoritative if the corresponding job
        # has reached COMPLETED status, preventing access to uncommitted or orphaned results.
        if job and job.status != EvaluationJobStatus.COMPLETED:
            result = None

        # Requirement 7: Ensure the API never reports a successful completed evaluation when its result is missing.
        # If the job reached COMPLETED but the result projection document has not been persisted/repaired yet,
        # report PROCESSING so the client continues polling and never receives an empty/corrupted completed response.
        if job and job.status == EvaluationJobStatus.COMPLETED and not result:
            status = EvaluationJobStatus.PROCESSING.value
            if not failure_reason:
                failure_reason = "Evaluation result projection is being finalized or recovered."

        # Check if human teacher review exists
        teacher_review_entity = await self.teacher_review_repo.get_by_submission_id(submission.id)
        teacher_review_dto = None
        if teacher_review_entity:
            teacher_review_dto = TeacherReviewDTO(
                id=teacher_review_entity.id,
                submission_id=teacher_review_entity.submission_id,
                evaluation_result_id=teacher_review_entity.evaluation_result_id,
                teacher_id=teacher_review_entity.teacher_id,
                teacher_email=teacher_review_entity.teacher_email,
                organization_id=teacher_review_entity.organization_id,
                overall_band_override=teacher_review_entity.overall_band_override,
                criteria_overrides=teacher_review_entity.criteria_overrides,
                feedback=teacher_review_entity.feedback,
                reviewed_at=teacher_review_entity.reviewed_at,
            )

        # Map criterion scores and feedback to dictionary structures for frontend
        criteria_scores_dict: dict[str, float | None] = {}
        criteria_feedback_dict: dict[str, str] = {}
        overall_band: float | None = None
        summary = ""
        strengths: list[str] = []
        weaknesses: list[str] = []
        suggestions: list[str] = []
        diagnosis_dict: dict[str, list[str]] = {}
        detections_list: list[dict[str, Any]] = []
        ai_model = ""

        if result:
            ai_model = f"{result.provider_name}/{result.model_name}"
            overall_band = result.overall_band
            summary = result.summary
            strengths = result.strengths
            weaknesses = result.weaknesses
            suggestions = result.suggestions

            # Populate criteriaScores
            if submission.task_type in (WritingTaskType.TASK_1, WritingTaskType.TASK_1_GT):
                criteria_scores_dict["taskAchievement"] = result.criteria_scores.task_achievement
                criteria_feedback_dict["taskAchievement"] = (
                    result.criteria_feedback.task_achievement
                )
            else:
                criteria_scores_dict["taskResponse"] = result.criteria_scores.task_response
                criteria_feedback_dict["taskResponse"] = result.criteria_feedback.task_response

            criteria_scores_dict["coherenceCohesion"] = result.criteria_scores.coherence_cohesion
            criteria_scores_dict["lexicalResource"] = result.criteria_scores.lexical_resource
            criteria_scores_dict["grammaticalRangeAccuracy"] = (
                result.criteria_scores.grammatical_range_accuracy
            )

            criteria_feedback_dict["coherenceCohesion"] = (
                result.criteria_feedback.coherence_cohesion
            )
            criteria_feedback_dict["lexicalResource"] = result.criteria_feedback.lexical_resource
            criteria_feedback_dict["grammaticalRangeAccuracy"] = (
                result.criteria_feedback.grammatical_range_accuracy
            )

            diagnosis_dict = {
                "taskIssues": result.diagnosis.task_issues,
                "coherenceIssues": result.diagnosis.coherence_issues,
                "lexicalIssues": result.diagnosis.lexical_issues,
                "grammarIssues": result.diagnosis.grammar_issues,
            }

            for det in result.detections:
                detections_list.append(
                    {
                        "category": det.category,
                        "label": det.label,
                        "line": det.line,
                        "issue": det.issue,
                        "whyItHurtsBand": det.why_it_hurts_band,
                        "fix": det.fix,
                        "wrongText": det.wrong_text,
                        "correctedText": det.corrected_text,
                    }
                )

        return WritingAnalysisResponseDTO(
            id=submission.id,
            studentUserId=submission.student_id,
            studentEmail=submission.student_email,
            taskType=submission.task_type.value,
            taskRefId=submission.task_ref_id,
            taskLabel=submission.task_label,
            setId=submission.task_ref_id,
            source=submission.source.value,
            submittedAt=submission.submitted_at,
            question=submission.question,
            questionTopic=submission.question_topic,
            questionMeta=submission.question_meta,
            visualAsset=submission.visual_asset,
            essayText=submission.essay_text,
            wordsCount=submission.words_count,
            durationSeconds=submission.duration_seconds,
            remainingSecondsAtSubmit=submission.remaining_seconds_at_submit,
            timeSpentSeconds=submission.time_spent_seconds,
            status=status,
            aiModel=ai_model,
            overallBand=overall_band,
            criteriaScores=criteria_scores_dict,
            criteriaFeedback=criteria_feedback_dict,
            summary=summary,
            strengths=strengths,
            weaknesses=weaknesses,
            suggestions=suggestions,
            diagnosis=diagnosis_dict,
            detections=detections_list,
            failureReason=failure_reason,
            teacherReview=teacher_review_dto,
            createdAt=submission.created_at,
            updatedAt=submission.updated_at,
        )


class ReviewWritingEvaluationUseCase:
    """Allows a teacher to provide qualitative feedback and score overrides without destroying AI evaluation."""

    def __init__(
        self,
        submission_repo: IWritingSubmissionRepository,
        result_repo: IWritingEvaluationResultRepository,
        teacher_review_repo: ITeacherReviewRepository,
    ):
        self.submission_repo = submission_repo
        self.result_repo = result_repo
        self.teacher_review_repo = teacher_review_repo

    async def execute(self, cmd: TeacherReviewCommand) -> TeacherReviewDTO:
        submission = await self.submission_repo.get_by_id(cmd.submission_id)
        if not submission:
            raise WritingSubmissionNotFoundException(
                f"Writing submission '{cmd.submission_id}' not found."
            )

        # F-08: Enforce strict tenant isolation on teacher review
        if cmd.reviewer_role != "platform_admin":
            if submission.organization_id is None and cmd.organization_id is not None:
                raise TeacherReviewForbiddenException(
                    "Organization teachers cannot review unaffiliated student submissions."
                )
            if (
                submission.organization_id is not None
                and cmd.organization_id != submission.organization_id
            ):
                raise TeacherReviewForbiddenException(
                    "Teacher cannot review a submission belonging to another organization."
                )

        eval_result = await self.result_repo.get_by_submission_id(cmd.submission_id)
        if not eval_result:
            raise WritingEvaluationResultNotFoundException(
                f"No AI evaluation found for submission '{cmd.submission_id}'. Review requires prior evaluation."
            )

        if cmd.overall_band_override is not None:
            if not is_valid_ielts_band(cmd.overall_band_override):
                raise InvalidSubmissionException(
                    f"Overall band override '{cmd.overall_band_override}' must be in [0.0, 9.0] in 0.5 increments."
                )

        for crit, score in cmd.criteria_overrides.items():
            if not is_valid_ielts_band(score):
                raise InvalidSubmissionException(
                    f"Criterion override for '{crit}' value '{score}' must be in [0.0, 9.0] in 0.5 increments."
                )

        review_id = f"rev_{uuid.uuid4().hex[:16]}"
        now = datetime.now(UTC)

        review = TeacherReview(
            id=review_id,
            submission_id=submission.id,
            evaluation_result_id=eval_result.id,
            teacher_id=cmd.teacher_id,
            teacher_email=cmd.teacher_email,
            organization_id=cmd.organization_id,
            overall_band_override=cmd.overall_band_override,
            criteria_overrides=cmd.criteria_overrides,
            feedback=cmd.feedback,
            reviewed_at=now,
            created_at=now,
            updated_at=now,
        )

        saved_review = await self.teacher_review_repo.create(review)

        return TeacherReviewDTO(
            id=saved_review.id,
            submission_id=saved_review.submission_id,
            evaluation_result_id=saved_review.evaluation_result_id,
            teacher_id=saved_review.teacher_id,
            teacher_email=saved_review.teacher_email,
            organization_id=saved_review.organization_id,
            overall_band_override=saved_review.overall_band_override,
            criteria_overrides=saved_review.criteria_overrides,
            feedback=saved_review.feedback,
            reviewed_at=saved_review.reviewed_at,
        )


class RetryEvaluationJobUseCase:
    """Allows retrying an eligible failed evaluation job."""

    def __init__(
        self,
        job_repo: IEvaluationJobRepository,
        submission_repo: IWritingSubmissionRepository,
        dispatcher: IEvaluationJobDispatcher,
    ):
        self.job_repo = job_repo
        self.submission_repo = submission_repo
        self.dispatcher = dispatcher

    async def execute(
        self,
        job_id: str,
        requester_user_id: str,
        requester_role: str,
        organization_id: str | None = None,
    ) -> EvaluationJob:
        job = await self.job_repo.get_by_id(job_id)
        if not job:
            raise EvaluationJobNotFoundException(f"Job '{job_id}' not found.")

        submission = await self.submission_repo.get_by_id(job.submission_id)
        if not submission:
            raise WritingSubmissionNotFoundException(f"Submission '{job.submission_id}' not found.")

        if requester_role == "student" and job.student_id != requester_user_id:
            raise WritingDomainException("Access denied.")

        if not job.can_retry():
            raise EvaluationAlreadyCompletedException(
                f"Job '{job_id}' cannot be retried (current status: '{job.status.value}', attempts: {job.attempt_count}/{job.max_attempts})."
            )

        job.status = EvaluationJobStatus.PENDING
        job.error_message = None
        job.updated_at = datetime.now(UTC)
        updated_job = await self.job_repo.update(job)

        await self.dispatcher.dispatch(updated_job, submission)
        refreshed = await self.job_repo.get_by_id(job_id)
        return refreshed or updated_job


class ReconcileOrphanedSubmissionsUseCase:
    """
    Scans for immutable writing submissions that lack an associated evaluation job
    (e.g., stranded by a process crash between submission creation and job creation).
    Creates replacement PENDING evaluation jobs conservatively and idempotently.
    """

    def __init__(
        self,
        submission_repo: IWritingSubmissionRepository,
        job_repo: IEvaluationJobRepository,
        dispatcher: IEvaluationJobDispatcher,
    ):
        self.submission_repo = submission_repo
        self.job_repo = job_repo
        self.dispatcher = dispatcher

    async def execute(self, older_than_seconds: int = 300, limit: int = 50) -> int:
        candidates = await self.submission_repo.list_unlinked_submissions(
            older_than_seconds=older_than_seconds, limit=limit
        )
        reconciled_count = 0
        now = datetime.now(UTC)

        for sub in candidates:
            # Recheck if job exists
            existing_job = await self.job_repo.get_by_submission_id(sub.id)
            if existing_job:
                continue

            idempotency_key = (
                f"recon:{sub.student_id}:{sub.task_ref_id}:{sub.attempt_number}:{sub.id}"
            )

            # Check if job exists by derived recon idempotency key
            existing_by_key = await self.job_repo.get_by_idempotency_key(idempotency_key)
            if existing_by_key:
                continue

            job_id = f"job_recon_{uuid.uuid4().hex[:12]}"
            job = EvaluationJob(
                id=job_id,
                submission_id=sub.id,
                student_id=sub.student_id,
                organization_id=sub.organization_id,
                status=EvaluationJobStatus.PENDING,
                attempt_count=0,
                max_attempts=3,
                idempotency_key=idempotency_key,
                created_at=now,
                updated_at=now,
            )

            try:
                saved_job = await self.job_repo.create(job)
                reconciled_count += 1
                await self.dispatcher.dispatch(saved_job, sub)
            except Exception:
                # Duplicate key or race with concurrent reconciliation: safe to ignore
                pass

        return reconciled_count


class ReconcileMissingEvaluationResultsUseCase:
    """
    Periodically identifies COMPLETED evaluation jobs whose evaluation_result_id
    does not resolve to an existing result document in writing_evaluation_results.

    1. Recovers the original evaluation result from job.durable_result_payload
       without calling the external AI provider again.
    2. Explicitly binds authoritative identity fields:
       - recovered_result.id == job.evaluation_result_id
       - recovered_result.job_id == job.id
       - recovered_result.submission_id == submission.id
       - recovered_result.student_id == submission.student_id
       - recovered_result.organization_id == submission.organization_id
    3. If the original result cannot be recovered (missing/corrupted payload,
       missing submission, or identity validation failure),
       transitions the job into an explicitly recoverable state (PENDING or FAILED)
       through a safe, fenced operation.
    4. Guarantees idempotent and concurrency-safe execution.
    """

    def __init__(
        self,
        job_repo: IEvaluationJobRepository,
        result_repo: IWritingEvaluationResultRepository,
        submission_repo: IWritingSubmissionRepository | None = None,
    ):
        self.job_repo = job_repo
        self.result_repo = result_repo
        self.submission_repo = submission_repo

    async def _transition_unrecoverable(self, job: EvaluationJob, reason: str) -> bool:
        if job.attempt_count < job.max_attempts:
            return await self.job_repo.reset_completed_job_to_recoverable(
                job_id=job.id,
                new_status=EvaluationJobStatus.PENDING,
                error_message=f"{reason}; reset to pending for retry.",
            )
        else:
            return await self.job_repo.reset_completed_job_to_recoverable(
                job_id=job.id,
                new_status=EvaluationJobStatus.FAILED,
                error_message=f"{reason}; exceeded max attempts ({job.max_attempts}).",
            )

    async def execute(self, older_than_seconds: int = 10, limit: int = 50) -> int:
        candidates = await self.job_repo.list_completed_without_results(
            older_than_seconds=older_than_seconds, limit=limit
        )
        reconciled_count = 0

        for job in candidates:
            # 1. Verify job exists and is eligible for reconciliation
            if job.status != EvaluationJobStatus.COMPLETED:
                continue

            # Recheck if exact authoritative result now exists to ensure idempotency against in-flight creates
            if job.evaluation_result_id:
                existing_res = await self.result_repo.get_by_id(job.evaluation_result_id)
                if (
                    existing_res
                    and existing_res.submission_id == job.submission_id
                    and existing_res.job_id == job.id
                ):
                    continue
            else:
                existing_by_sub = await self.result_repo.get_by_submission_id(job.submission_id)
                if existing_by_sub and (
                    not existing_by_sub.job_id or existing_by_sub.job_id == job.id
                ):
                    # Heal legacy job by linking to existing result
                    job.evaluation_result_id = existing_by_sub.id
                    await self.job_repo.update(job)
                    continue

            # 2. Resolve associated submission and verify tenant/student bindings
            submission: WritingSubmission | None = None
            if self.submission_repo:
                submission = await self.submission_repo.get_by_id(job.submission_id)
                if not submission:
                    logger.warning(
                        f"Associated submission '{job.submission_id}' for job '{job.id}' not found during reconciliation."
                    )
                    transitioned = await self._transition_unrecoverable(
                        job, f"Associated submission '{job.submission_id}' not found"
                    )
                    if transitioned:
                        reconciled_count += 1
                    continue

                # 3. Verify submission belongs to the same student and organization referenced by the job
                if submission.student_id != job.student_id:
                    logger.warning(
                        f"Submission student '{submission.student_id}' does not match job student '{job.student_id}'."
                    )
                    transitioned = await self._transition_unrecoverable(
                        job, "Submission student does not match job student"
                    )
                    if transitioned:
                        reconciled_count += 1
                    continue

                if job.organization_id and submission.organization_id != job.organization_id:
                    logger.warning(
                        f"Submission org '{submission.organization_id}' does not match job org '{job.organization_id}'."
                    )
                    transitioned = await self._transition_unrecoverable(
                        job, "Submission organization does not match job organization"
                    )
                    if transitioned:
                        reconciled_count += 1
                    continue

            # 4. Attempt recovery from durable_result_payload without calling external AI provider
            if job.durable_result_payload:
                try:
                    payload = dict(job.durable_result_payload)
                    recovered_result = WritingEvaluationResult(**payload)

                    # 5. Explicitly bind all authoritative identity fields
                    if job.evaluation_result_id:
                        recovered_result.id = job.evaluation_result_id
                    recovered_result.job_id = job.id
                    recovered_result.submission_id = (
                        submission.id if submission else job.submission_id
                    )
                    recovered_result.student_id = (
                        submission.student_id if submission else job.student_id
                    )
                    recovered_result.organization_id = (
                        submission.organization_id if submission else job.organization_id
                    )

                    # 6. Verify result ID is consistent with job's evaluation_result_id
                    if job.evaluation_result_id and recovered_result.id != job.evaluation_result_id:
                        raise WritingDomainException(
                            "Result ID mismatch with job evaluation_result_id."
                        )

                    # 7. Persist using existing idempotent repository mechanism
                    await self.result_repo.create(recovered_result)
                    reconciled_count += 1
                    continue
                except Exception as exc:
                    logger.warning(
                        f"Failed to recover result from durable_result_payload for job '{job.id}': {exc}"
                    )

            # If durable_result_payload cannot be recovered, transition job into an explicitly recoverable state
            # Safe fenced operation: only updates if job is still in COMPLETED status in MongoDB
            transitioned = await self._transition_unrecoverable(
                job, "Evaluation result projection missing or unrecoverable"
            )
            if transitioned:
                reconciled_count += 1

        return reconciled_count
