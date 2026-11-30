from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.modules.examinations.domain.entities import SectionType


class CoreExamRequest(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        str_strip_whitespace=True,
        extra="ignore",
    )


class StartAttemptRequest(CoreExamRequest):
    test_id: str = Field(alias="testId")
    section: SectionType = SectionType.LISTENING
    assignment_id: str | None = Field(default=None, alias="assignmentId")
    duration_seconds: int | None = Field(default=None, alias="durationSeconds")


class SaveAnswersRequest(CoreExamRequest):
    answers: dict[str, Any] = Field(default_factory=dict)


class SubmitAttemptRequest(CoreExamRequest):
    submit_reason: str = Field(default="manual", alias="submitReason")
    answers: dict[str, Any] | None = None
    # Legacy fields ignored or extracted if answers wasn't passed directly
    time_spent_seconds: int | None = Field(default=None, alias="timeSpentSeconds")
    evaluation: dict[str, Any] | None = None
    block_results: list[dict[str, Any]] | None = Field(default=None, alias="blockResults")
