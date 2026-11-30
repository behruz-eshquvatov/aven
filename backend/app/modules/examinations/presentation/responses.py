from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.examinations.application.dtos import (
    AttemptDetailDTO,
    AttemptResultDTO,
    ExaminationEvaluationDTO,
)


class CoreExamResponse(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        extra="ignore",
    )


class StartAttemptResponse(CoreExamResponse):
    attempt: AttemptDetailDTO


class AttemptDetailResponse(CoreExamResponse):
    attempt: AttemptDetailDTO


class SaveAnswersResponse(CoreExamResponse):
    attempt_id: str = Field(alias="attemptId")
    saved: bool = True
    remaining_seconds: int = Field(alias="remainingSeconds")
    server_time: datetime = Field(alias="serverTime")


class SubmitAttemptResponse(CoreExamResponse):
    attempt: AttemptResultDTO
    evaluation: ExaminationEvaluationDTO


class AttemptResultResponse(CoreExamResponse):
    attempt: AttemptResultDTO
    evaluation: ExaminationEvaluationDTO


class StudentAttemptsListResponse(CoreExamResponse):
    count: int
    attempts: list[AttemptResultDTO]
