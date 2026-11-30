from pydantic import BaseModel, ConfigDict, Field


class UpdateStudentProfileRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, populate_by_name=True)

    full_name: str | None = Field(None, alias="fullName")
    bio: str | None = None
    target_band: float | None = Field(None, alias="targetBand", ge=0.0, le=9.0)


class UpdateTeacherProfileRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, populate_by_name=True)

    full_name: str | None = Field(None, alias="fullName")
    bio: str | None = None
    specialization: str | None = None


class SetPhoneExemptionRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    mode: str = Field(..., description="'default', 'temporary_4h', or 'permanent_7d'")


class LegacyPasswordUpdateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, populate_by_name=True)

    current_password: str = Field(..., alias="currentPassword")
    new_password: str = Field(..., alias="newPassword")
    confirm_new_password: str | None = Field(None, alias="confirmNewPassword")
    confirm_password: str | None = Field(None, alias="confirmPassword")


class RequestEmailChangeOtpRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, populate_by_name=True)

    current_password: str = Field(..., alias="currentPassword")
    next_email: str | None = Field(None, alias="nextEmail")
    email: str | None = None


class VerifyEmailChangeOtpRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, populate_by_name=True)

    next_email: str | None = Field(None, alias="nextEmail")
    email: str | None = None
    code: str
