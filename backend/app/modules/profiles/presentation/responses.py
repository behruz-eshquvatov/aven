from pydantic import BaseModel, ConfigDict, Field

from app.modules.profiles.application.dtos import (
    PhoneExemptionDTO,
    StudentProfileDTO,
    TeacherProfileDTO,
)


class StudentProfileResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    profile: StudentProfileDTO


class TeacherProfileResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    profile: TeacherProfileDTO


class PhoneExemptionResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    message: str = "Phone exemption updated successfully."
    phone_exemption: PhoneExemptionDTO = Field(
        ..., alias="phoneExemption", serialization_alias="phoneExemption"
    )
