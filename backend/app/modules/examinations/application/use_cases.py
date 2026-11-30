from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

from app.core.exceptions import (
    EntityNotFoundException,
    ExamStateException,
    PermissionDeniedException,
)
from app.modules.assignments.public import IAssignmentService
from app.modules.classrooms.public import IClassroomService
from app.modules.enrollment.public import IEnrollmentService
from app.modules.examinations.application.dtos import (
    AttemptDetailDTO,
    AttemptResultDTO,
    ExaminationEvaluationDTO,
    PublicQuestionSnapshotDTO,
    QuestionResultDTO,
    SaveAnswersCommand,
    StartAttemptCommand,
    SubmitAttemptCommand,
    TeacherAssignmentResultsDTO,
    TeacherAttemptSummaryDTO,
)
from app.modules.examinations.application.interfaces import (
    IContentRepository,
    IExaminationAttemptRepository,
)
from app.modules.examinations.domain.entities import (
    AttemptStatus,
    ExaminationAttempt,
    QuestionSnapshotItem,
    SectionType,
)
from app.modules.examinations.domain.exceptions import (
    AssignmentContentMismatchException,
    AssignmentExpiredException,
    AssignmentNotAvailableException,
    AssignmentNotFoundException,
    AssignmentOrganizationMismatchException,
    AttemptAlreadyFinalizedException,
    AttemptExpiredException,
    AttemptNotFoundException,
    InvalidQuestionException,
    StudentNotEnrolledException,
    UnauthorizedAttemptAccessException,
)
from app.modules.examinations.domain.scoring import evaluate_examination_attempt
from app.modules.study_activity.public import IStudyActivityService


def server_now() -> datetime:
    dt = datetime.now(UTC)
    return dt.replace(microsecond=(dt.microsecond // 1000) * 1000)


def _map_snapshot_to_public(
    items: list[QuestionSnapshotItem],
) -> list[PublicQuestionSnapshotDTO]:
    return [
        PublicQuestionSnapshotDTO(
            questionId=q.question_id,
            questionNumber=q.question_number,
            blockId=q.block_id,
            partNumber=q.part_number,
            blockType=q.block_type,
            questionFamily=q.question_family,
            instruction=q.instruction,
            maxWords=q.max_words,
            displayTitle=q.display_title,
            options=q.options,
        )
        for q in items
    ]


def _map_attempt_to_detail(attempt: ExaminationAttempt, now: datetime) -> AttemptDetailDTO:
    remaining = attempt.calculate_remaining_seconds(now)
    return AttemptDetailDTO(
        id=attempt.id,
        studentId=attempt.student_id,
        testId=attempt.test_id,
        testTitle=attempt.test_title,
        section=attempt.section.value,
        status=attempt.status.value,
        attemptNumber=attempt.attempt_number,
        durationSeconds=attempt.duration_seconds,
        remainingSeconds=remaining,
        serverTime=now,
        startedAt=attempt.started_at,
        expiresAt=attempt.expires_at,
        submittedAt=attempt.submitted_at,
        submitReason=attempt.submit_reason,
        savedAnswers=attempt.saved_answers,
        questions=_map_snapshot_to_public(attempt.question_snapshot),
    )


def map_attempt_to_result(attempt: ExaminationAttempt) -> AttemptResultDTO:
    eval_dto = None
    if attempt.evaluation:
        eval_dto = ExaminationEvaluationDTO(
            rawScore=attempt.evaluation.raw_score,
            totalQuestions=attempt.evaluation.total_questions,
            percentage=attempt.evaluation.percentage,
            bandScore=attempt.evaluation.band_score,
            incorrectCount=attempt.evaluation.incorrect_count,
            incorrectQuestionNumbers=attempt.evaluation.incorrect_question_numbers,
            results=[
                QuestionResultDTO(
                    questionId=r.question_id,
                    questionNumber=r.question_number,
                    studentAnswer=r.student_answer,
                    acceptedAnswers=r.accepted_answers,
                    isCorrect=r.is_correct,
                )
                for r in attempt.evaluation.results
            ],
        )
    else:
        eval_dto = ExaminationEvaluationDTO(
            rawScore=0,
            totalQuestions=0,
            percentage=0.0,
            bandScore=0.0,
            incorrectCount=0,
            incorrectQuestionNumbers=[],
            results=[],
        )

    return AttemptResultDTO(
        id=attempt.id,
        studentId=attempt.student_id,
        testId=attempt.test_id,
        testTitle=attempt.test_title,
        section=attempt.section.value,
        status=attempt.status.value,
        attemptNumber=attempt.attempt_number,
        submittedAt=attempt.submitted_at,
        submitReason=attempt.submit_reason,
        evaluation=eval_dto,
    )


class StartExaminationAttemptUseCase:
    def __init__(
        self,
        attempt_repo: IExaminationAttemptRepository,
        content_repo: IContentRepository,
        assignment_service: IAssignmentService | None = None,
        enrollment_service: IEnrollmentService | None = None,
    ):
        self.attempt_repo = attempt_repo
        self.content_repo = content_repo
        self.assignment_service = assignment_service
        self.enrollment_service = enrollment_service

    async def execute(self, cmd: StartAttemptCommand) -> AttemptDetailDTO:
        now = server_now()

        # If this attempt is linked to an assignment, validate assignment constraints
        if cmd.assignment_id:
            if not self.assignment_service or not self.enrollment_service:
                raise ValueError(
                    "Assignment and enrollment services are required for assigned attempts."
                )
            assignment = await self.assignment_service.get_assignment(cmd.assignment_id)
            if not assignment:
                raise AssignmentNotFoundException(cmd.assignment_id)
            if assignment.status != "published":
                raise AssignmentNotAvailableException(cmd.assignment_id, assignment.status)

            # Cross-organization access check
            if cmd.organization_id and assignment.organization_id:
                if cmd.organization_id != assignment.organization_id:
                    raise AssignmentOrganizationMismatchException(cmd.assignment_id)
            elif assignment.organization_id and not cmd.organization_id:
                cmd.organization_id = assignment.organization_id

            # Enrollment check: Is the student enrolled in the classroom?
            is_enrolled = await self.enrollment_service.is_student_in_class(
                assignment.classroom_id, cmd.student_id
            )
            if not is_enrolled:
                raise StudentNotEnrolledException(cmd.student_id, assignment.classroom_id)

            # Content reference validation
            if assignment.content_ref_id and assignment.content_ref_id != cmd.test_id:
                raise AssignmentContentMismatchException(
                    cmd.assignment_id, assignment.content_ref_id, cmd.test_id
                )

            # Deadline validation
            if assignment.due_at:
                due_utc = (
                    assignment.due_at
                    if assignment.due_at.tzinfo
                    else assignment.due_at.replace(tzinfo=UTC)
                )
                if now > due_utc:
                    raise AssignmentExpiredException(cmd.assignment_id, due_utc.isoformat())

        # Check existing active attempt
        active = await self.attempt_repo.get_active_attempt(cmd.student_id, cmd.test_id)
        if active:
            if active.is_expired(now):
                # Auto-expire previously abandoned session
                evaluation = evaluate_examination_attempt(
                    active.question_snapshot, active.saved_answers, active.section
                )
                active.mark_expired(evaluation, now)
                await self.attempt_repo.save(active)
            else:
                # Return current in-progress attempt
                return _map_attempt_to_detail(active, now)

        # Load authoritative content snapshot
        title, snapshot, default_duration = await self.content_repo.get_test_snapshot(
            cmd.test_id, cmd.section
        )

        duration = cmd.duration_seconds if cmd.duration_seconds else default_duration
        duration = max(60, duration)  # at least 1 minute
        grace = 15  # 15 seconds grace period for network latency

        expires_at = now + timedelta(seconds=duration)
        attempt_count = await self.attempt_repo.count_attempts(cmd.student_id, cmd.test_id)

        attempt = ExaminationAttempt(
            id=f"att_{uuid4().hex[:16]}",
            student_id=cmd.student_id,
            organization_id=cmd.organization_id,
            assignment_id=cmd.assignment_id,
            test_id=cmd.test_id,
            test_title=title,
            section=cmd.section,
            status=AttemptStatus.IN_PROGRESS,
            attempt_number=attempt_count + 1,
            duration_seconds=duration,
            grace_period_seconds=grace,
            started_at=now,
            expires_at=expires_at,
            submitted_at=None,
            submit_reason=None,
            question_snapshot=snapshot,
            saved_answers={},
            evaluation=None,
            created_at=now,
            updated_at=now,
        )

        await self.attempt_repo.save(attempt)
        return _map_attempt_to_detail(attempt, now)


class GetActiveAttemptUseCase:
    def __init__(self, attempt_repo: IExaminationAttemptRepository):
        self.attempt_repo = attempt_repo

    async def execute(self, student_id: str, test_id: str) -> AttemptDetailDTO | None:
        now = server_now()
        active = await self.attempt_repo.get_active_attempt(student_id, test_id)
        if not active:
            return None

        if active.is_expired(now):
            evaluation = evaluate_examination_attempt(
                active.question_snapshot, active.saved_answers, active.section
            )
            active.mark_expired(evaluation, now)
            await self.attempt_repo.save(active)
            return None

        return _map_attempt_to_detail(active, now)


class GetAttemptUseCase:
    def __init__(self, attempt_repo: IExaminationAttemptRepository):
        self.attempt_repo = attempt_repo

    async def execute(self, attempt_id: str, student_id: str) -> AttemptDetailDTO:
        now = server_now()
        attempt = await self.attempt_repo.get_by_id(attempt_id)
        if not attempt:
            raise AttemptNotFoundException(attempt_id)

        if attempt.student_id != student_id:
            raise UnauthorizedAttemptAccessException(attempt_id)

        if attempt.is_active() and attempt.is_expired(now):
            evaluation = evaluate_examination_attempt(
                attempt.question_snapshot, attempt.saved_answers, attempt.section
            )
            attempt.mark_expired(evaluation, now)
            await self.attempt_repo.save(attempt)

        return _map_attempt_to_detail(attempt, now)


class SaveAnswersUseCase:
    def __init__(self, attempt_repo: IExaminationAttemptRepository):
        self.attempt_repo = attempt_repo

    async def execute(self, cmd: SaveAnswersCommand) -> AttemptDetailDTO:
        now = server_now()
        attempt = await self.attempt_repo.get_by_id(cmd.attempt_id)
        if not attempt:
            raise AttemptNotFoundException(cmd.attempt_id)

        if attempt.student_id != cmd.student_id:
            raise UnauthorizedAttemptAccessException(cmd.attempt_id)

        if not attempt.is_active():
            raise AttemptAlreadyFinalizedException(attempt.id, attempt.status.value)

        if attempt.is_expired(now):
            evaluation = evaluate_examination_attempt(
                attempt.question_snapshot, attempt.saved_answers, attempt.section
            )
            attempt.mark_expired(evaluation, now)
            await self.attempt_repo.save(attempt)
            raise AttemptExpiredException(attempt.id)

        # Validate question IDs
        valid_q_ids = {q.question_id for q in attempt.question_snapshot}
        for q_id, val in cmd.answers.items():
            if q_id not in valid_q_ids:
                raise InvalidQuestionException(q_id)
            attempt.save_answer(q_id, val, now)

        await self.attempt_repo.update_answers(attempt.id, attempt.saved_answers)
        return _map_attempt_to_detail(attempt, now)


class SubmitExaminationAttemptUseCase:
    def __init__(
        self,
        attempt_repo: IExaminationAttemptRepository,
        study_activity_service: IStudyActivityService | None = None,
    ):
        self.attempt_repo = attempt_repo
        self.study_activity = study_activity_service

    async def execute(self, cmd: SubmitAttemptCommand) -> AttemptResultDTO:
        now = server_now()
        attempt = await self.attempt_repo.get_by_id(cmd.attempt_id)
        if not attempt:
            raise AttemptNotFoundException(cmd.attempt_id)

        if attempt.student_id != cmd.student_id:
            raise UnauthorizedAttemptAccessException(cmd.attempt_id)

        # Submission Idempotency: return existing result if already finalized
        if not attempt.is_active():
            return map_attempt_to_result(attempt)

        # Merge final answers if supplied
        if cmd.final_answers:
            valid_q_ids = {q.question_id for q in attempt.question_snapshot}
            for q_id, val in cmd.final_answers.items():
                if q_id in valid_q_ids:
                    attempt.saved_answers[q_id] = val

        # Authoritative server evaluation
        evaluation = evaluate_examination_attempt(
            attempt.question_snapshot, attempt.saved_answers, attempt.section
        )

        if attempt.is_expired(now):
            attempt.mark_expired(evaluation, now)
        else:
            attempt.mark_submitted(evaluation, cmd.submit_reason, now)

        await self.attempt_repo.save(attempt)

        # Record study activity asynchronously / non-blocking
        if self.study_activity:
            try:
                time_spent_mins = max(
                    1,
                    int((now - attempt.started_at).total_seconds() / 60),
                )
                event_type = (
                    "listening_practice_completed"
                    if attempt.section == SectionType.LISTENING
                    else "reading_practice_completed"
                    if attempt.section == SectionType.READING
                    else "examination_completed"
                )
                await self.study_activity.record_activity(
                    student_id=attempt.student_id,
                    event_type=event_type,
                    organization_id=attempt.organization_id,
                    source_resource_type="examination_attempt",
                    source_resource_id=attempt.id,
                    duration_minutes=time_spent_mins,
                    metadata={
                        "test_id": attempt.test_id,
                        "test_title": attempt.test_title,
                        "section": attempt.section.value,
                        "raw_score": evaluation.raw_score,
                        "band_score": evaluation.band_score,
                        "percentage": evaluation.percentage,
                    },
                )
            except Exception:
                # Do not fail submission if study activity tracking fails
                pass

        return map_attempt_to_result(attempt)


class GetAttemptResultUseCase:
    def __init__(self, attempt_repo: IExaminationAttemptRepository):
        self.attempt_repo = attempt_repo

    async def execute(self, attempt_id: str, student_id: str) -> AttemptResultDTO:
        attempt = await self.attempt_repo.get_by_id(attempt_id)
        if not attempt:
            raise AttemptNotFoundException(attempt_id)

        if attempt.student_id != student_id:
            raise UnauthorizedAttemptAccessException(attempt_id)

        if attempt.is_active():
            raise ExamStateException(
                "Attempt is still in progress. Please submit before viewing final results."
            )

        return map_attempt_to_result(attempt)


class ListStudentAttemptsUseCase:
    def __init__(self, attempt_repo: IExaminationAttemptRepository):
        self.attempt_repo = attempt_repo

    async def execute(
        self,
        student_id: str,
        limit: int = 50,
        status: Any = None,
    ) -> list[AttemptResultDTO]:
        attempts = await self.attempt_repo.list_by_student(student_id, limit=limit, status=status)
        return [map_attempt_to_result(a) for a in attempts]


class GetTeacherStudentAttemptsUseCase:
    def __init__(
        self,
        attempt_repo: IExaminationAttemptRepository,
        classroom_service: IClassroomService,
        enrollment_service: IEnrollmentService,
    ):
        self.attempt_repo = attempt_repo
        self.classroom_service = classroom_service
        self.enrollment_service = enrollment_service

    async def execute(
        self,
        teacher_id: str,
        student_id: str,
        class_id: str | None = None,
        user_roles: list[str] | None = None,
    ) -> list[TeacherAttemptSummaryDTO]:
        roles = user_roles or []
        is_admin = "platform_admin" in roles or "organization_admin" in roles

        if class_id:
            classroom = await self.classroom_service.get_classroom(class_id)
            if not classroom:
                raise EntityNotFoundException("Classroom", class_id)
            if not is_admin and classroom.teacher_id != teacher_id:
                raise PermissionDeniedException("You do not teach this classroom.")
            is_enrolled = await self.enrollment_service.is_student_in_class(class_id, student_id)
            if not is_enrolled:
                raise PermissionDeniedException("Student is not enrolled in this classroom.")
        elif not is_admin:
            student_class_id = await self.enrollment_service.get_student_active_class_id(student_id)
            if not student_class_id:
                raise PermissionDeniedException(
                    "Student is not enrolled in any of your active classes."
                )
            classroom = await self.classroom_service.get_classroom(student_class_id)
            if not classroom or classroom.teacher_id != teacher_id:
                raise PermissionDeniedException("You do not have access to this student.")

        return await self.list_authorized_student_attempts(student_id)

    async def list_authorized_student_attempts(
        self, student_id: str
    ) -> list[TeacherAttemptSummaryDTO]:
        """Map native attempts after the caller has verified the student's classroom access."""
        raw_attempts = await self.attempt_repo.list_by_student(student_id, limit=100)
        return [
            TeacherAttemptSummaryDTO(
                id=a.id,
                studentId=a.student_id,
                testId=a.test_id,
                testTitle=a.test_title,
                section=a.section.value,
                status=a.status.value,
                attemptNumber=a.attempt_number,
                durationSeconds=a.duration_seconds,
                rawScore=a.evaluation.raw_score if a.evaluation else None,
                totalQuestions=a.evaluation.total_questions if a.evaluation else None,
                bandScore=a.evaluation.band_score if a.evaluation else None,
                startedAt=a.started_at,
                submittedAt=a.submitted_at,
                assignmentId=a.assignment_id,
            )
            for a in raw_attempts
        ]


class GetTeacherAttemptDetailUseCase:
    def __init__(
        self,
        attempt_repo: IExaminationAttemptRepository,
        classroom_service: IClassroomService,
        enrollment_service: IEnrollmentService,
    ):
        self.attempt_repo = attempt_repo
        self.classroom_service = classroom_service
        self.enrollment_service = enrollment_service

    async def execute(
        self,
        teacher_id: str,
        attempt_id: str,
        user_roles: list[str] | None = None,
    ) -> AttemptResultDTO:
        attempt = await self.attempt_repo.get_by_id(attempt_id)
        if not attempt:
            raise AttemptNotFoundException(attempt_id)

        roles = user_roles or []
        is_admin = "platform_admin" in roles or "organization_admin" in roles

        if not is_admin:
            student_class_id = await self.enrollment_service.get_student_active_class_id(
                attempt.student_id
            )
            if not student_class_id:
                raise PermissionDeniedException("Student is not enrolled in your classrooms.")
            classroom = await self.classroom_service.get_classroom(student_class_id)
            if not classroom or classroom.teacher_id != teacher_id:
                raise PermissionDeniedException(
                    "You do not have permission to view this student's attempt."
                )

        return map_attempt_to_result(attempt)


class GetTeacherAssignmentResultsUseCase:
    def __init__(
        self,
        attempt_repo: IExaminationAttemptRepository,
        classroom_service: IClassroomService,
        assignment_service: IAssignmentService,
    ):
        self.attempt_repo = attempt_repo
        self.classroom_service = classroom_service
        self.assignment_service = assignment_service

    async def execute(
        self,
        teacher_id: str,
        class_id: str,
        assignment_id: str,
        user_roles: list[str] | None = None,
    ) -> TeacherAssignmentResultsDTO:
        roles = user_roles or []
        is_admin = "platform_admin" in roles or "organization_admin" in roles

        classroom = await self.classroom_service.get_classroom(class_id)
        if not classroom:
            raise EntityNotFoundException("Classroom", class_id)
        if not is_admin and classroom.teacher_id != teacher_id:
            raise PermissionDeniedException("You do not teach this classroom.")

        assignment = await self.assignment_service.get_assignment(assignment_id)
        if not assignment:
            raise AssignmentNotFoundException(assignment_id)
        if assignment.classroom_id != class_id:
            raise PermissionDeniedException("Assignment does not belong to this classroom.")

        attempts = await self.attempt_repo.list_by_assignment(assignment_id)
        summaries = [
            TeacherAttemptSummaryDTO(
                id=a.id,
                studentId=a.student_id,
                testId=a.test_id,
                testTitle=a.test_title,
                section=a.section.value,
                status=a.status.value,
                attemptNumber=a.attempt_number,
                durationSeconds=a.duration_seconds,
                rawScore=a.evaluation.raw_score if a.evaluation else None,
                totalQuestions=a.evaluation.total_questions if a.evaluation else None,
                bandScore=a.evaluation.band_score if a.evaluation else None,
                startedAt=a.started_at,
                submittedAt=a.submitted_at,
                assignmentId=a.assignment_id,
            )
            for a in attempts
        ]

        completed = [
            s
            for s in summaries
            if s.status == AttemptStatus.SUBMITTED.value and s.band_score is not None
        ]
        avg_band = (
            round(sum(s.band_score for s in completed) / len(completed), 1) if completed else None
        )

        return TeacherAssignmentResultsDTO(
            assignmentId=assignment_id,
            classroomId=class_id,
            totalAttempts=len(summaries),
            completedAttempts=len(completed),
            averageBandScore=avg_band,
            attempts=summaries,
        )
