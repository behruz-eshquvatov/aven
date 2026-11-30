from abc import ABC, abstractmethod

from app.modules.writing.application.dtos import (
    EvaluationRequestDTO,
    EvaluationResponseDTO,
)
from app.modules.writing.domain.entities import (
    EvaluationJob,
    EvaluationJobStatus,
    TeacherReview,
    WritingEvaluationResult,
    WritingSubmission,
)


class IWritingSubmissionRepository(ABC):
    @abstractmethod
    async def create(self, submission: WritingSubmission) -> WritingSubmission: ...

    @abstractmethod
    async def get_by_id(self, submission_id: str) -> WritingSubmission | None: ...

    @abstractmethod
    async def list_by_student(
        self, student_id: str, limit: int = 50, skip: int = 0
    ) -> list[WritingSubmission]: ...

    @abstractmethod
    async def list_by_organization(
        self, organization_id: str, limit: int = 50, skip: int = 0
    ) -> list[WritingSubmission]: ...

    @abstractmethod
    async def count_attempts(self, student_id: str, task_ref_id: str) -> int: ...

    @abstractmethod
    async def delete_by_id(self, submission_id: str) -> bool: ...

    @abstractmethod
    async def list_unlinked_submissions(
        self, older_than_seconds: int = 300, limit: int = 50
    ) -> list[WritingSubmission]: ...


class IEvaluationJobRepository(ABC):
    @abstractmethod
    async def create(self, job: EvaluationJob) -> EvaluationJob: ...

    @abstractmethod
    async def get_by_id(self, job_id: str) -> EvaluationJob | None: ...

    @abstractmethod
    async def get_by_submission_id(self, submission_id: str) -> EvaluationJob | None: ...

    @abstractmethod
    async def get_by_idempotency_key(self, idempotency_key: str) -> EvaluationJob | None: ...

    @abstractmethod
    async def update(self, job: EvaluationJob) -> EvaluationJob: ...

    @abstractmethod
    async def update_with_fencing(self, job: EvaluationJob, expected_lease_token: str) -> bool: ...

    @abstractmethod
    async def renew_lease(
        self, job_id: str, lease_token: str, extension_seconds: int = 300
    ) -> bool: ...

    @abstractmethod
    async def list_pending(self, limit: int = 10) -> list[EvaluationJob]: ...

    @abstractmethod
    async def claim_job(
        self, job_id: str, worker_id: str, lock_timeout_seconds: int = 300
    ) -> EvaluationJob | None: ...

    @abstractmethod
    async def reclaim_stale_jobs(self, stale_timeout_seconds: int = 300) -> list[EvaluationJob]: ...

    @abstractmethod
    async def list_completed_without_results(
        self, older_than_seconds: int = 10, limit: int = 50
    ) -> list[EvaluationJob]: ...

    @abstractmethod
    async def reset_completed_job_to_recoverable(
        self,
        job_id: str,
        new_status: EvaluationJobStatus,
        error_message: str | None = None,
    ) -> bool: ...


class IWritingEvaluationResultRepository(ABC):
    @abstractmethod
    async def create(self, result: WritingEvaluationResult) -> WritingEvaluationResult: ...

    @abstractmethod
    async def get_by_id(self, result_id: str) -> WritingEvaluationResult | None: ...

    @abstractmethod
    async def get_by_submission_id(self, submission_id: str) -> WritingEvaluationResult | None: ...

    @abstractmethod
    async def get_by_job_id(self, job_id: str) -> WritingEvaluationResult | None: ...


class ITeacherReviewRepository(ABC):
    @abstractmethod
    async def create(self, review: TeacherReview) -> TeacherReview: ...

    @abstractmethod
    async def get_by_submission_id(self, submission_id: str) -> TeacherReview | None: ...


class IAIEvaluationProvider(ABC):
    """
    Independent AI evaluation provider interface.

    Allows plugging in:
    - Mock Evaluator (for deterministic local tests)
    - Future AI inference service
    - OpenAI-compatible adapter
    - OpenRouter adapter
    without modifying core application use cases or domain rules.
    """

    @abstractmethod
    async def evaluate(self, request: EvaluationRequestDTO) -> EvaluationResponseDTO: ...

    @abstractmethod
    def get_provider_name(self) -> str: ...


class IEvaluationJobDispatcher(ABC):
    """Dispatcher interface for asynchronous job processing."""

    @abstractmethod
    async def dispatch(self, job: EvaluationJob, submission: WritingSubmission) -> None: ...
