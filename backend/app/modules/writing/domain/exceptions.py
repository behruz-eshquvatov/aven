class WritingDomainException(Exception):
    """Base domain exception for Writing module."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class WritingSubmissionNotFoundException(WritingDomainException):
    """Raised when a writing submission does not exist."""


class EvaluationJobNotFoundException(WritingDomainException):
    """Raised when an evaluation job does not exist."""


class WritingEvaluationResultNotFoundException(WritingDomainException):
    """Raised when an evaluation result does not exist."""


class InvalidSubmissionException(WritingDomainException):
    """Raised when submission payload is malformed or violates invariants."""


class DuplicateEvaluationException(WritingDomainException):
    """Raised when an evaluation is already pending or completed for the submission."""


class EvaluationJobLeaseLostException(WritingDomainException):
    """Raised when a worker attempts to update a job whose lease expired or was superseded."""


class EvaluationAlreadyCompletedException(WritingDomainException):
    """Raised when attempting to re-evaluate or modify a completed evaluation."""


class TeacherReviewForbiddenException(WritingDomainException):
    """Raised when teacher is not authorized to review or override the submission."""


class InvalidEvaluatorResponseException(WritingDomainException):
    """Raised when an AI evaluator returns an invalid or malformed result."""


class EvaluatorProviderException(WritingDomainException):
    """Raised when external AI inference provider crashes or fails."""


class EvaluationJobTimeoutException(WritingDomainException):
    """Raised when an evaluation job exceeds its execution time budget."""
