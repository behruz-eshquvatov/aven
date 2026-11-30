from pydantic import BaseModel, ConfigDict, Field


class CheckEmailRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    email: str


class StartRegisterRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, populate_by_name=True)

    full_name: str = Field(..., alias="fullName")
    email: str
    password: str
    confirm_password: str = Field(..., alias="confirmPassword")
    role: str = "student"
    organization_id: str | None = Field(default=None, alias="organizationId")
    remember_me: bool = Field(default=True, alias="rememberMe")


class VerifyRegisterOtpRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, populate_by_name=True)

    email: str
    otp: str
    remember_me: bool = Field(default=True, alias="rememberMe")


class DirectRegisterRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, populate_by_name=True)

    full_name: str = Field(..., alias="fullName")
    email: str
    password: str
    confirm_password: str = Field(..., alias="confirmPassword")
    role: str = "student"
    organization_id: str | None = Field(default=None, alias="organizationId")
    remember_me: bool = Field(default=True, alias="rememberMe")


class LoginRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, populate_by_name=True)

    email: str
    password: str
    remember_me: bool = Field(default=True, alias="rememberMe")


class ForgotPasswordRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    email: str
    role: str | None = None


class VerifyResetPasswordTokenRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    token: str


class ResetPasswordRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, populate_by_name=True)

    token: str
    password: str
    confirm_password: str = Field(..., alias="confirmPassword")


class ChangePasswordRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, populate_by_name=True)

    current_password: str = Field(..., alias="currentPassword")
    new_password: str = Field(..., alias="newPassword")
    confirm_password: str = Field(..., alias="confirmPassword")
