from pydantic import BaseModel, ConfigDict, Field

from app.modules.writing.domain.entities import VisualAsset


class SubmitWritingAnalysisRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    set_id: str = Field(alias="setId")
    task_type: str | None = Field(default=None, alias="taskType")
    attempt_category: str = Field(default="", alias="attemptCategory")
    source_type: str = Field(default="", alias="sourceType")
    source: str = "manual"
    submitted_at: str | None = Field(default=None, alias="submittedAt")
    words_count: int = Field(default=0, alias="wordsCount")
    essay_text: str = Field(max_length=25000, alias="essayText")
    question: str = ""
    question_topic: str = Field(default="", alias="questionTopic")
    question_meta: list[str] = Field(default_factory=list, alias="questionMeta")
    visual_asset: VisualAsset | None = Field(default=None, alias="visualAsset")
    duration_seconds: int = Field(default=0, alias="durationSeconds")
    remaining_seconds_at_submit: int = Field(default=0, alias="remainingSecondsAtSubmit")
    time_spent_seconds: int = Field(default=0, alias="timeSpentSeconds")
    idempotency_key: str | None = Field(default=None, alias="idempotencyKey")
    session_id: str | None = Field(default=None, alias="sessionId")
    exam_session_id: str | None = Field(default=None, alias="examSessionId")


class TeacherReviewRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    overall_band_override: float | None = Field(default=None, alias="overallBandOverride")
    criteria_overrides: dict[str, float] = Field(default_factory=dict, alias="criteriaOverrides")
    feedback: str = ""
