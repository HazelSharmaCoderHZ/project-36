import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


USERNAME_PATTERN = re.compile(r"^[a-z0-9_]{3,30}$")
EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


class RegisterRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=False)

    username: str = Field(min_length=3, max_length=30)
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=12, max_length=128)

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        value = value.strip().casefold()
        if not USERNAME_PATTERN.fullmatch(value):
            raise ValueError("Use 3–30 lowercase letters, numbers, or underscores.")
        return value

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.strip().casefold()
        if len(value) > 320 or not EMAIL_PATTERN.fullmatch(value):
            raise ValueError("Enter a valid email address.")
        return value


class LoginRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=False)

    username_or_email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("username_or_email")
    @classmethod
    def normalize_identifier(cls, value: str) -> str:
        return value.strip().casefold()


class SafeUser(BaseModel):
    id: int
    username: str
    display_name: str

    @classmethod
    def from_user(cls, user) -> "SafeUser":
        return cls(id=user.id, username=user.username, display_name=user.display_name)


class CsrfResponse(BaseModel):
    csrf_token: str


class AuthMessage(BaseModel):
    message: Literal["Registered", "Logged out"]


class AuthError(BaseModel):
    detail: str
