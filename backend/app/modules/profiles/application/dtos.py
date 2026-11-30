from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class PhoneExemptionDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    is_exempt: bool = Field(False, alias="isExempt")
    exempt_until: datetime | None = Field(None, alias="exemptUntil")
    exemption_type: str = Field("none", alias="exemptionType")
    granted_by_teacher_id: str | None = Field(None, alias="grantedByTeacherId")
    granted_at: datetime | None = Field(None, alias="grantedAt")


class StudentProfileDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    student_id: str = Field(..., alias="studentId")
    full_name: str = Field(..., alias="fullName")
    email: str
    bio: str = ""
    member_since: str = Field("April 2026", alias="memberSince")
    target_band: float | None = Field(None, alias="targetBand")
    current_estimated_band: float | None = Field(None, alias="currentEstimatedBand")
    subscription: dict[str, Any] = Field(default_factory=dict)
    payment_method: dict[str, Any] = Field(default_factory=dict, alias="paymentMethod")
    security: dict[str, Any] = Field(default_factory=dict)
    phone_exemption: PhoneExemptionDTO = Field(
        default_factory=PhoneExemptionDTO, alias="phoneExemption"
    )
    created_at: datetime | None = Field(None, alias="createdAt")


class TeacherProfileDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    teacher_id: str = Field(..., alias="teacherId")
    full_name: str = Field(..., alias="fullName")
    email: str
    bio: str = ""
    specialization: str = "IELTS Preparation"
    teaching_experience_years: int = Field(5, alias="teachingExperienceYears")
    created_at: datetime | None = Field(None, alias="createdAt")


class UpdateStudentProfileCommand(BaseModel):
    student_id: str
    full_name: str | None = None
    bio: str | None = None
    target_band: float | None = None


class UpdateTeacherProfileCommand(BaseModel):
    teacher_id: str
    full_name: str | None = None
    bio: str | None = None
    specialization: str | None = None


class SetPhoneExemptionCommand(BaseModel):
    student_id: str
    teacher_id: str
    mode: str  # 'default', 'temporary_4h', 'permanent_7d'
