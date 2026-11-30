from pydantic import BaseModel, ConfigDict, Field

from app.modules.identity.application.dtos import UserDTO


class AuthSuccessResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    message: str = "Authenticated successfully."
    access_token: str = Field(..., alias="accessToken")
    remember_me: bool = Field(default=True, alias="rememberMe")
    user: UserDTO


class SimpleMessageResponse(BaseModel):
    message: str


class CheckEmailResponse(BaseModel):
    available: bool
    message: str
