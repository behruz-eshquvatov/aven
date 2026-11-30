import asyncio
from typing import TYPE_CHECKING

from app.core.logging import logger
from app.modules.writing.application.interfaces import IEvaluationJobDispatcher
from app.modules.writing.domain.entities import EvaluationJob, WritingSubmission

if TYPE_CHECKING:
    from app.modules.writing.application.use_cases import ProcessEvaluationJobUseCase


class AsyncioEvaluationJobDispatcher(IEvaluationJobDispatcher):
    """
    Asynchronous in-process job dispatcher using asyncio tasks.

    Does not block the HTTP submission request while ensuring
    authoritative state transitions in MongoDB.
    """

    def __init__(self, process_use_case: "ProcessEvaluationJobUseCase"):
        self.process_use_case = process_use_case

    async def dispatch(self, job: EvaluationJob, submission: WritingSubmission) -> None:
        async def _run():
            try:
                logger.info(f"Starting async background evaluation for job '{job.id}'...")
                await self.process_use_case.execute(job.id)
                logger.info(f"Async evaluation for job '{job.id}' completed successfully.")
            except Exception as exc:
                logger.error(f"Async background evaluation for job '{job.id}' failed: {exc}")

        # Fire background task on current asyncio event loop
        asyncio.create_task(_run())


class ImmediateEvaluationJobDispatcher(IEvaluationJobDispatcher):
    """
    Synchronous dispatcher that evaluates immediately.

    Ideal for deterministic unit/integration tests and development flows.
    """

    def __init__(self, process_use_case: "ProcessEvaluationJobUseCase"):
        self.process_use_case = process_use_case

    async def dispatch(self, job: EvaluationJob, submission: WritingSubmission) -> None:
        try:
            await self.process_use_case.execute(job.id)
        except Exception as exc:
            logger.warning(f"Immediate evaluation for job '{job.id}' failed: {exc}")
