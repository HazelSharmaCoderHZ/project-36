from datetime import datetime

from pydantic import BaseModel


class NotificationActor(BaseModel):
    id: int
    username: str
    display_name: str
    has_profile_picture: bool


class NotificationView(BaseModel):
    id: int
    type: str
    actor: NotificationActor
    post_id: int | None
    comment_preview: str | None
    created_at: datetime
    is_read: bool


class NotificationPage(BaseModel):
    items: list[NotificationView]
    total: int
    limit: int
    offset: int
    has_more: bool


class UnreadCount(BaseModel):
    count: int


class ReadResult(BaseModel):
    updated: bool
