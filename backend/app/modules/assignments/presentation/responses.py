from pydantic import BaseModel, ConfigDict

from app.modules.assignments.application.dtos import AssignmentDTO


class AssignmentDetailResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    assignment: AssignmentDTO


class AssignmentListResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    assignments: list[AssignmentDTO]
