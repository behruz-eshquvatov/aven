import httpx
from pydantic import BaseModel, Field, ValidationError

from app.modules.writing.application.dtos import EvaluationRequestDTO, EvaluationResponseDTO
from app.modules.writing.application.interfaces import IAIEvaluationProvider
from app.modules.writing.domain.entities import CriteriaFeedback, CriteriaScores, WritingTaskType
from app.modules.writing.domain.exceptions import EvaluatorProviderException
from app.modules.writing.domain.scoring import calculate_writing_task_band


class Task2Score(BaseModel):
    model_version: str = Field(alias="modelVersion")
    criteria_scores: CriteriaScores = Field(alias="criteriaScores")


class Task2Scorer(IAIEvaluationProvider):
    def __init__(self, scorer_url: str, default_provider: IAIEvaluationProvider):
        self.scorer_url = scorer_url.rstrip("/")
        self.default_provider = default_provider

    def get_provider_name(self) -> str:
        return "aven_task2_scorer"

    async def evaluate(self, request: EvaluationRequestDTO) -> EvaluationResponseDTO:
        if request.task_type != WritingTaskType.TASK_2:
            return await self.default_provider.evaluate(request)

        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(60, connect=5)) as client:
                response = await client.post(
                    f"{self.scorer_url}/score",
                    json={"question": request.question_prompt, "essay": request.essay_text},
                )
                response.raise_for_status()
                score = Task2Score.model_validate_json(response.content)
        except (httpx.HTTPError, ValidationError) as exc:
            raise EvaluatorProviderException("The Task 2 scorer could not evaluate this essay.") from exc

        band = calculate_writing_task_band(score.criteria_scores, request.task_type)
        return EvaluationResponseDTO(
            model_name="roberta-features",
            model_version=score.model_version,
            provider_name=self.get_provider_name(),
            criteria_scores=score.criteria_scores,
            criteria_feedback=CriteriaFeedback(),
            summary=f"The Task 2 scoring model estimated an overall band of {band:.1f}.",
        )
