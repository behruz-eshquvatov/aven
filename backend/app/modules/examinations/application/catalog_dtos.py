from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class PaginationDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    total: int = 0
    page: int = 1
    limit: int = 10
    total_pages: int = Field(1, alias="totalPages")
    has_prev_page: bool = Field(False, alias="hasPrevPage")
    has_next_page: bool = Field(False, alias="hasNextPage")


class ProgressionDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    status: str = "available"
    access_status: str = Field("unlocked", alias="accessStatus")


class ListeningTestSummaryDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(..., alias="_id")
    title: str = ""
    section: str = "listening"
    module: str = "academic"
    total_questions: int = Field(40, alias="totalQuestions")
    status: str = "published"
    parts_count: int = Field(0, alias="partsCount")
    total_blocks: int = Field(0, alias="totalBlocks")
    progress_status: str = Field("available", alias="progressStatus")
    access_status: str = Field("unlocked", alias="accessStatus")
    progression: ProgressionDTO = Field(default_factory=ProgressionDTO)
    created_at: str | None = Field(None, alias="createdAt")
    updated_at: str | None = Field(None, alias="updatedAt")


class ListeningPartBlockDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    block_id: str = Field(..., alias="blockId")
    audio_id: str = Field("", alias="audioId")
    audio_ref: str = Field("", alias="audioRef")
    order: float | None = None
    question_range: dict[str, int] = Field(default_factory=dict, alias="questionRange")
    has_audio: bool = Field(False, alias="hasAudio")
    block_type: str = Field("", alias="blockType")
    question_family: str = Field("", alias="questionFamily")
    display_title: str = Field("", alias="displayTitle")
    instruction: dict[str, Any] = Field(default_factory=dict)
    questions_count: int = Field(0, alias="questionsCount")


class ListeningPartGroupDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    task_id: str = Field(..., alias="taskId")
    test_id: str = Field(..., alias="testId")
    test_title: str = Field("", alias="testTitle")
    module: str = "academic"
    status: str = "published"
    part_number: int = Field(1, alias="partNumber")
    question_range: dict[str, int] = Field(default_factory=dict, alias="questionRange")
    blocks: list[ListeningPartBlockDTO] = Field(default_factory=list)
    blocks_count: int = Field(0, alias="blocksCount")
    total_questions_in_blocks: int = Field(0, alias="totalQuestionsInBlocks")
    progress_status: str = Field("available", alias="progressStatus")
    access_status: str = Field("unlocked", alias="accessStatus")
    progression: ProgressionDTO = Field(default_factory=ProgressionDTO)
    task_ref_id: str = Field("", alias="taskRefId")
    updated_at: str | None = Field(None, alias="updatedAt")
    created_at: str | None = Field(None, alias="createdAt")


class ListeningPartProgressDTO(ProgressionDTO):
    sequence_order: int = Field(alias="sequenceOrder")
    is_locked: bool = Field(alias="isLocked")
    is_available: bool = Field(alias="isAvailable")
    is_completed: bool = Field(alias="isCompleted")
    completed_at: str | None = Field(alias="completedAt")
    latest_attempt_number: float | None = Field(alias="latestAttemptNumber")


class ListeningPartTestDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(alias="_id")
    title: str
    module: str
    status: str


class ListeningPartDetailDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    part_number: int = Field(alias="partNumber")
    question_range: dict[str, float] = Field(alias="questionRange")
    blocks: list[ListeningPartBlockDTO]
    task_id: str = Field(alias="taskId")
    test_id: str = Field(alias="testId")
    test_title: str = Field(alias="testTitle")
    blocks_count: int = Field(alias="blocksCount")
    task_ref_id: str = Field(alias="taskRefId")
    progress_status: str = Field(alias="progressStatus")
    access_status: str = Field(alias="accessStatus")
    progression: ListeningPartProgressDTO


class ListeningPartSourcesDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    listening_tests: str = Field("listening_tests", alias="listeningTests")
    listening_blocks: str = Field(alias="listeningBlocks")
    listening_audios: str = Field("listening_audios", alias="listeningAudios")


class ListeningPartResponseDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    test: ListeningPartTestDTO
    part: ListeningPartDetailDTO
    source_collection: ListeningPartSourcesDTO = Field(alias="sourceCollection")


class ListeningBlockSummaryDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(..., alias="_id")
    block_type: str = Field("", alias="blockType")
    question_family: str = Field("", alias="questionFamily")
    instruction: dict[str, Any] = Field(default_factory=dict)
    display_title: str = Field("", alias="displayTitle")
    questions_count: int = Field(0, alias="questionsCount")
    question_numbers: list[int] = Field(default_factory=list, alias="questionNumbers")
    has_audio: bool = Field(False, alias="hasAudio")
    progress_status: str = Field("available", alias="progressStatus")
    access_status: str = Field("unlocked", alias="accessStatus")
    progression: ProgressionDTO = Field(default_factory=ProgressionDTO)


class ListeningFamilyGroupDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    question_family: str = Field(..., alias="questionFamily")
    count: int = 0
    block_types: list[str] = Field(default_factory=list, alias="blockTypes")


class ReadingTestSummaryDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(..., alias="_id")
    title: str = ""
    test_number: int | None = Field(None, alias="testNumber")
    status: str = "published"
    passages_count: int = Field(0, alias="passagesCount")
    total_questions: int = Field(40, alias="totalQuestions")
    passages: list[dict[str, Any]] = Field(default_factory=list)
    progress_status: str = Field("available", alias="progressStatus")
    access_status: str = Field("unlocked", alias="accessStatus")
    progression: ProgressionDTO = Field(default_factory=ProgressionDTO)
    created_at: str | None = Field(None, alias="createdAt")
    updated_at: str | None = Field(None, alias="updatedAt")


class ReadingPassageGroupDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    passage_id: str = Field(..., alias="passageId")
    passage_number: int | None = Field(None, alias="passageNumber")
    question_range: dict[str, int] = Field(default_factory=dict, alias="questionRange")
    passage: dict[str, Any] | None = None
    blocks: list[dict[str, Any]] = Field(default_factory=list)
    progress_status: str = Field("available", alias="progressStatus")
    access_status: str = Field("unlocked", alias="accessStatus")
    progression: ProgressionDTO = Field(default_factory=ProgressionDTO)
