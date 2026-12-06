from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr

Username = Annotated[str, Field(pattern=r"^[A-Za-z0-9_][A-Za-z0-9_-]{2,29}$", min_length=3, max_length=30)]
NewPassword = Annotated[SecretStr, Field(min_length=12, max_length=128)]
EnteredPassword = Annotated[SecretStr, Field(min_length=1, max_length=128)]
ResetToken = Annotated[SecretStr, Field(min_length=43, max_length=43)]


class EmailRequest(BaseModel):
    email: EmailStr


class RegisterRequest(EmailRequest):
    username: Username
    password: NewPassword


class LoginRequest(EmailRequest):
    password: EnteredPassword


class ResetPasswordRequest(BaseModel):
    token: ResetToken
    new_password: NewPassword


class UsernameRequest(BaseModel):
    username: Username


class ChangePasswordRequest(BaseModel):
    current_password: EnteredPassword
    new_password: NewPassword


class PlayerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    username: str


class MessageResponse(BaseModel):
    message: str
