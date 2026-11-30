from pydantic import BaseModel, ConfigDict, Field, model_serializer

from app.modules.classrooms.application.dtos import ClassroomDTO, ClassroomOverviewDTO


class ClassroomDetailResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    classroom: ClassroomDTO = Field(..., alias="class", serialization_alias="class")

    @model_serializer(mode="wrap")
    def serialize_with_compat(self, handler):
        data = handler(self)
        if "class" in data and "classroom" not in data:
            data["classroom"] = data["class"]
        return data


class ClassroomListResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    classes: list[ClassroomDTO]


class ClassroomOverviewResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    overview: ClassroomOverviewDTO
