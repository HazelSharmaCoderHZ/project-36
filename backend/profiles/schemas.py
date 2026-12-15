import unicodedata
from datetime import datetime

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


def clean_profile_text(value: str, *, allow_newlines: bool = False) -> str:
    value = unicodedata.normalize("NFC", value).strip()
    if any(
        unicodedata.category(char) in {"Cc", "Cs"}
        and not (allow_newlines and char in "\n\t")
        for char in value
    ):
        raise ValueError("Text contains unsupported control characters.")
    return value


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=False, extra="forbid")

    display_name: str | None = Field(default=None, min_length=1, max_length=80)
    bio: str | None = Field(default=None, max_length=300)

    @field_validator("display_name")
    @classmethod
    def validate_display_name(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("Display name cannot be empty.")
        value = clean_profile_text(value)
        if not value:
            raise ValueError("Display name cannot be empty.")
        if len(value) > 80:
            raise ValueError("Display name must be at most 80 characters.")
        return value

    @field_validator("bio")
    @classmethod
    def validate_bio(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = clean_profile_text(value.replace("\r\n", "\n").replace("\r", "\n"), allow_newlines=True)
        if len(value) > 300:
            raise ValueError("Biography must be at most 300 characters.")
        return value or None


class ProfileView(BaseModel):
    id: int
    username: str
    display_name: str
    bio: str | None
    created_at: datetime
    post_count: int
    follower_count: int
    following_count: int
    has_profile_picture: bool
    is_private: bool
    relationship_status: Literal["self", "none", "pending", "accepted"] = "self"
