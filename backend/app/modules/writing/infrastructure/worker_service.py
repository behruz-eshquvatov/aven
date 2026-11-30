import asyncio
from typing import TYPE_CHECKING

from pymongo.asynchronous.database import AsyncDatabase

from app.core.logging import logger
from app.modules.writing.application.interfaces import IAIEvaluationProvider
from app.modules.writing.infrastructure.evaluators.mock_evaluator import MockWritingEvaluator
from app.modules.writing.infrastructure.repositories import (
    PyMongoEvaluationJobRepository,
    PyMongoWritingEvaluationResultRepository,
    PyMongoWritingSubmissionRepository,
)

if TYPE_CHECKING:
    pass


class WritingEvaluationWorkerService:
    """
    MongoDB-backed background worker service for processing writing evaluation jobs.

    Features:
    - Periodically discovers PENDING jobs in MongoDB and processes them.
    - Recovers and processes abandoned or stale jobs stranded during server restarts.
    - Runs in the background of FastAPI lifespan without blocking the main event loop.
    - Gracefully stops on application shutdown.
    """

    def __init__(
        self,
        db: AsyncDatabase,
        eval_provider: IAIEvaluationProvider | None = None,
        poll_interval_seconds: float = 2.0,
        worker_id: str = "writing_worker_primary",
    ):
        self.db = db
        self.sub_repo = PyMongoWritingSubmissionRepository(db)
        self.job_repo = PyMongoEvaluationJobRepository(db)
        self.result_repo = PyMongoWritingEvaluationResultRepository(db)
        self.eval_provider = eval_provider or MockWritingEvaluator()
        self.poll_interval_seconds = poll_interval_seconds
        self.worker_id = worker_id
        self._running = False
        self._task: asyncio.Task | None = None

        # Lazily instantiate use cases to avoid circular import
        from app.modules.writing.application.use_cases import (
            ProcessEvaluationJobUseCase,
            ReconcileMissingEvaluationResultsUseCase,
            ReconcileOrphanedSubmissionsUseCase,
        )
        from app.modules.writing.infrastructure.job_dispatcher import (
            ImmediateEvaluationJobDispatcher,
        )

        self.process_uc: ProcessEvaluationJobUseCase = ProcessEvaluationJobUseCase(
            self.sub_repo, self.job_repo, self.result_repo, self.eval_provider
        )
        self.reconcile_uc: ReconcileOrphanedSubmissionsUseCase = (
            ReconcileOrphanedSubmissionsUseCase(
                self.sub_repo,
                self.job_repo,
                ImmediateEvaluationJobDispatcher(self.process_uc),
            )
        )
        self.reconcile_missing_results_uc: ReconcileMissingEvaluationResultsUseCase = (
            ReconcileMissingEvaluationResultsUseCase(self.job_repo, self.result_repo, self.sub_repo)
        )

    async def start(self) -> None:
        """Start the background polling loop."""
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._worker_loop())
        logger.info(f"WritingEvaluationWorkerService started (worker_id={self.worker_id}).")

    async def stop(self) -> None:
        """Gracefully stop the background worker."""
        if not self._running:
            return
        self._running = False
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info(f"WritingEvaluationWorkerService stopped (worker_id={self.worker_id}).")

    async def run_reconciliation(self, older_than_seconds: int = 300, limit: int = 20) -> int:
        """Scan and recover orphaned writing submissions lacking evaluation jobs."""
        try:
            return await self.reconcile_uc.execute(
                older_than_seconds=older_than_seconds, limit=limit
            )
        except Exception as exc:
            logger.warning(f"Reconciliation error in worker {self.worker_id}: {exc}")
            return 0

    async def run_missing_results_reconciliation(
        self, older_than_seconds: int = 10, limit: int = 20
    ) -> int:
        """Scan and repair completed evaluation jobs with missing result projections."""
        try:
            return await self.reconcile_missing_results_uc.execute(
                older_than_seconds=older_than_seconds, limit=limit
            )
        except Exception as exc:
            logger.warning(
                f"Missing results reconciliation error in worker {self.worker_id}: {exc}"
            )
            return 0

    async def run_once(self, limit: int = 10) -> int:
        """
        Poll and process up to `limit` pending jobs once.
        Useful for deterministic execution, test setups, and on-demand batches.
        """
        pending_jobs = await self.job_repo.list_pending(limit=limit)
        processed_count = 0
        for job in pending_jobs:
            try:
                await self.process_uc.execute(job.id, worker_id=self.worker_id)
                processed_count += 1
            except Exception as exc:
                logger.warning(f"Worker {self.worker_id} failed processing job '{job.id}': {exc}")
        return processed_count

    async def _worker_loop(self) -> None:
        """Continuous background polling loop."""
        loop_counter = 0
        while self._running:
            try:
                processed = await self.run_once(limit=5)

                # Periodically run reconciliation every ~30 polling cycles (~60s)
                loop_counter += 1
                if loop_counter >= 30:
                    loop_counter = 0
                    await self.run_reconciliation(older_than_seconds=300)
                    await self.run_missing_results_reconciliation(older_than_seconds=10)

                # If jobs were found and processed, loop immediately; otherwise wait poll_interval
                if processed == 0:
                    await asyncio.sleep(self.poll_interval_seconds)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.error(f"Unexpected error in writing worker loop: {exc}")
                await asyncio.sleep(self.poll_interval_seconds)
