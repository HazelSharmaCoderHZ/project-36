import unicodedata
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

CAPTION_MAX_LENGTH = 2200


def clean_caption(value: str) -> str:
    value = unicodedata.normalize("NFC", value.replace("\r\n", "\n").replace("\r", "\n")).strip()
    if len(value) > CAPTION_MAX_LENGTH:
        raise ValueError(f"Caption must be at most {CAPTION_MAX_LENGTH} characters.")
    if any(unicodedata.category(char) in {"Cc", "Cs"} and char not in "\n\t" for char in value):
        raise ValueError("Caption contains unsupported control characters.")
    return value


COMMENT_MAX_LENGTH = 1000


def clean_comment(value: str) -> str:
    value = unicodedata.normalize("NFC", value.replace("\r\n", "\n").replace("\r", "\n")).strip()
    if not value:
        raise ValueError("Comment cannot be empty.")
    if len(value) > COMMENT_MAX_LENGTH:
        raise ValueError(f"Comment must be at most {COMMENT_MAX_LENGTH} characters.")
    if any(unicodedata.category(char) in {"Cc", "Cs"} and char not in "\n\t" for char in value):
        raise ValueError("Comment contains unsupported control characters.")
    return value


class CaptionUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=False, extra="forbid")

    caption: str = Field(max_length=CAPTION_MAX_LENGTH)

    @field_validator("caption")
    @classmethod
    def normalize_caption(cls, value: str) -> str:
        return clean_caption(value)


class CommentInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=False, extra="forbid")

    body: str = Field(max_length=COMMENT_MAX_LENGTH)

    @field_validator("body")
    @classmethod
    def normalize_body(cls, value: str) -> str:
        return clean_comment(value)


class PostAuthor(BaseModel):
    id: int
    username: str
    display_name: str


class PostView(BaseModel):
    id: int
    author: PostAuthor
    caption: str
    image_url: str
    created_at: datetime
    like_count: int
    comment_count: int
    liked_by_current_user: bool
    can_comment: bool = True


class PostPage(BaseModel):
    items: list[PostView]
    total: int
    limit: int
    offset: int
    has_more: bool


class PostDeleted(BaseModel):
    deleted: bool


class LikeResult(BaseModel):
    post_id: int
    like_count: int
    liked_by_current_user: bool


class CommentView(BaseModel):
    id: int
    post_id: int
    author: PostAuthor
    body: str
    created_at: datetime
    updated_at: datetime
    can_edit: bool
    can_delete: bool


class CommentPage(BaseModel):
    items: list[CommentView]
    total: int
    limit: int
    offset: int
    has_more: bool


class CommentDeleted(BaseModel):
    deleted: bool
