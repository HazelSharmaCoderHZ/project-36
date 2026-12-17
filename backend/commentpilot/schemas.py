from datetime import datetime
from typing import Literal

from pydantic import BaseModel


SentimentLabel = Literal["positive", "neutral", "negative"]


class SentimentDistributionItem(BaseModel):
    count: int
    percentage: float


class CommentSentimentItem(BaseModel):
    comment_id: int
    author_id: int
    username: str
    display_name: str
    body: str
    created_at: datetime
    sentiment: SentimentLabel


class CommentPilotResponse(BaseModel):
    post_id: int
    total_eligible_comments: int
    analyzed_comments: int
    distribution: dict[SentimentLabel, SentimentDistributionItem]
    comments: list[CommentSentimentItem]
    engine: str
    engine_version: str
    complete: bool
    selection_method: str | None
    summary: str
