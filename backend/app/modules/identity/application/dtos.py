from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class UserDTO(BaseModel):
    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    id: str
    email: str
    full_name: str = Field(..., alias="fullName")
    role: str
    organization: str = ""
    organization_id: str = Field(default="", alias="organizationId")
    organization_name: str = Field(default="", alias="organizationName")
    created_at: datetime | None = Field(default=None, alias="createdAt")


class AuthTokensDTO(BaseModel):
    access_token: str
    refresh_token: str
    remember_me: bool
    user: UserDTO


class StartRegisterCommand(BaseModel):
    full_name: str
    email: str
    password: str
    confirm_password: str
    role: str
    organization_id: str | None = None
    remember_me: bool = True


class VerifyRegisterOtpCommand(BaseModel):
    email: str
    otp: str
    remember_me: bool = True


class LoginCommand(BaseModel):
    email: str
    password: str
    remember_me: bool = True
    user_agent: str | None = None
    ip_address: str | None = None


class RefreshTokenCommand(BaseModel):
    refresh_token: str
    user_agent: str | None = None
    ip_address: str | None = None


class RequestPasswordResetCommand(BaseModel):
    email: str
    role: str | None = None


class VerifyPasswordResetTokenCommand(BaseModel):
    token: str


class ResetPasswordCommand(BaseModel):
    token: str
    password: str
    confirm_password: str


class ChangePasswordCommand(BaseModel):
    user_id: str
    current_password: str
    new_password: str
    confirm_password: str
