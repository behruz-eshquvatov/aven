from app.core.exceptions import (
    EntityNotFoundException,
    ExamStateException,
    PermissionDeniedException,
    ValidationException,
)


class AttemptNotFoundException(EntityNotFoundException):
    def __init__(self, attempt_id: str):
        super().__init__(entity_name="ExaminationAttempt", identifier=attempt_id)


class TestNotFoundException(EntityNotFoundException):
    def __init__(self, test_id: str):
        super().__init__(entity_name="ExaminationTest", identifier=test_id)


class AttemptAlreadyFinalizedException(ExamStateException):
    def __init__(self, attempt_id: str, status: str):
        super().__init__(
            message=f"Attempt '{attempt_id}' is already finalized with status '{status}' and cannot be altered.",
            error_code="ATTEMPT_ALREADY_FINALIZED",
        )


class AttemptExpiredException(ExamStateException):
    def __init__(self, attempt_id: str):
        super().__init__(
            message=f"Attempt '{attempt_id}' timer has expired. Answers can no longer be accepted.",
            error_code="ATTEMPT_EXPIRED",
        )


class UnauthorizedAttemptAccessException(PermissionDeniedException):
    def __init__(self, attempt_id: str):
        super().__init__(
            message=f"You are not authorized to view or modify attempt '{attempt_id}'."
        )


class InvalidQuestionException(ValidationException):
    def __init__(self, question_id: str):
        super().__init__(
            message=f"Question '{question_id}' does not belong to the locked attempt snapshot.",
            details={"question_id": question_id},
        )


class AssignmentNotFoundException(EntityNotFoundException):
    def __init__(self, assignment_id: str):
        super().__init__(entity_name="Assignment", identifier=assignment_id)


class AssignmentNotAvailableException(ExamStateException):
    def __init__(self, assignment_id: str, status: str):
        super().__init__(
            message=f"Assignment '{assignment_id}' is not available (status: '{status}').",
            error_code="ASSIGNMENT_NOT_AVAILABLE",
        )


class AssignmentExpiredException(ExamStateException):
    def __init__(self, assignment_id: str, due_at: str):
        super().__init__(
            message=f"Assignment '{assignment_id}' deadline has passed ({due_at}). Late submissions not permitted.",
            error_code="ASSIGNMENT_EXPIRED",
        )


class StudentNotEnrolledException(PermissionDeniedException):
    def __init__(self, student_id: str, classroom_id: str):
        super().__init__(
            message=f"Student '{student_id}' is not enrolled in classroom '{classroom_id}' for this assignment."
        )


class AssignmentContentMismatchException(ValidationException):
    def __init__(self, assignment_id: str, expected_content: str, requested_content: str):
        super().__init__(
            message=f"Assignment '{assignment_id}' specifies content '{expected_content}' but '{requested_content}' was requested.",
            details={"expected": expected_content, "requested": requested_content},
        )


class AssignmentOrganizationMismatchException(PermissionDeniedException):
    def __init__(self, assignment_id: str):
        super().__init__(
            message=f"Cross-organization assignment access denied for assignment '{assignment_id}'."
        )
