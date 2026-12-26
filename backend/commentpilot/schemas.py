from datetime import datetime
from typing import Literal

from pydantic import BaseModel


SentimentLabel = Literal["positive", "neutral", "negative"]
IntentCategory = Literal["Question", "Appreciation", "Suggestion", "Complaint", "General"]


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
    primary_intent: IntentCategory
    additional_intents: list[IntentCategory]


class CommentPilotResponse(BaseModel):
    post_id: int
    total_eligible_comments: int
    analyzed_comments: int
    distribution: dict[SentimentLabel, SentimentDistributionItem]
    primary_intent_distribution: dict[IntentCategory, SentimentDistributionItem]
    detected_intent_distribution: dict[IntentCategory, SentimentDistributionItem]
    question_count: int
    suggestion_count: int
    complaint_count: int
    actionable_summary: str
    intent_engine: str
    intent_engine_version: str
    comments: list[CommentSentimentItem]
    engine: str
    engine_version: str
    complete: bool
    selection_method: str | None
    summary: str
