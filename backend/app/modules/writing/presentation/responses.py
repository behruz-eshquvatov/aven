from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.modules.writing.application.dtos import (
    TeacherReviewDTO,
    WritingAnalysisResponseDTO,
)


class WritingAnalysisEnvelopeResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    analysis: WritingAnalysisResponseDTO
    message: str = "Writing essay evaluated successfully."


class TeacherReviewEnvelopeResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    review: TeacherReviewDTO
    message: str = "Teacher review recorded successfully."


class CatalogPagination(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    total: int = 0
    page: int = 1
    limit: int = 20
    total_pages: int = Field(default=1, alias="totalPages")
    has_prev_page: bool = Field(default=False, alias="hasPrevPage")
    has_next_page: bool = Field(default=False, alias="hasNextPage")


class WritingTask1CatalogListResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    items: list[dict[str, Any]]
    total: int = 0
    count: int = 0
    page: int = 1
    limit: int = 20
    pagination: CatalogPagination = Field(default_factory=CatalogPagination)
    filters: dict[str, Any] = Field(default_factory=dict)


class WritingTask2CatalogListResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    items: list[dict[str, Any]]
    total: int = 0
    count: int = 0
    page: int = 1
    limit: int = 20
    pagination: CatalogPagination = Field(default_factory=CatalogPagination)
    filters: dict[str, Any] = Field(default_factory=dict)
