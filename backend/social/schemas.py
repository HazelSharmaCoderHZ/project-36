from datetime import datetime

from pydantic import BaseModel


class RelationshipView(BaseModel):
    user_id: int
    state: str


class AccountSummary(BaseModel):
    id: int
    username: str
    display_name: str
    relationship_status: str = "none"


class AccountPage(BaseModel):
    items: list[AccountSummary]
    total: int
    limit: int
    offset: int
    has_more: bool


class FollowRequestView(BaseModel):
    id: int
    user: AccountSummary
    created_at: datetime


class FollowRequestPage(BaseModel):
    items: list[FollowRequestView]
    total: int
    limit: int
    offset: int
    has_more: bool


class BlockView(BaseModel):
    blocked: bool
