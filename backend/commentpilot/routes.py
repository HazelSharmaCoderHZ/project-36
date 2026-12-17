import threading
import time
from collections import defaultdict, deque
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from backend.access import blocked_user_ids
from backend.auth.dependencies import get_current_user
from backend.auth.security import enforce_csrf
from backend.beforepost.routes import get_sentiment_service
from backend.commentpilot.schemas import (
    CommentPilotResponse,
    CommentSentimentItem,
    SentimentDistributionItem,
)
from backend.database.config import get_db
from backend.models import Comment, Post, User
from ml.sentiment_service import SentimentService

router = APIRouter()
DbSession = Annotated[Session, Depends(get_db)]
CsrfHeader = Annotated[str | None, Header(alias="X-CSRF-Token")]
MAX_COMMENTS_PER_REQUEST = 500
REQUEST_LIMIT = 10
WINDOW_SECONDS = 60
LABELS = ("positive", "neutral", "negative")
ORDERING = "oldest_first_created_at_then_comment_id"


class CommentPilotRateLimiter:
    """Process-local sliding window, keyed by authenticated user ID."""

    def __init__(self, limit: int = REQUEST_LIMIT, window_seconds: int = WINDOW_SECONDS):
        self.limit = limit
        self.window_seconds = window_seconds
        self._events: dict[int, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, user_id: int, now: float | None = None) -> None:
        current = time.monotonic() if now is None else now
        with self._lock:
            events = self._events[user_id]
            while events and current - events[0] >= self.window_seconds:
                events.popleft()
            if len(events) >= self.limit:
                raise HTTPException(
                    status_code=429,
                    detail="Comment analysis limit reached. Try again shortly.",
                    headers={"Retry-After": str(self.window_seconds)},
                )
            events.append(current)

    def clear(self) -> None:
        with self._lock:
            self._events.clear()


analysis_limiter = CommentPilotRateLimiter()


@router.post("/{post_id}/commentpilot/analyze", response_model=CommentPilotResponse)
def analyze_post_comments(
    post_id: int,
    request: Request,
    response: Response,
    db: DbSession,
    csrf: CsrfHeader = None,
    user: User = Depends(get_current_user),
    service: SentimentService = Depends(get_sentiment_service),
) -> CommentPilotResponse:
    enforce_csrf(request, csrf)
    post = db.get(Post, post_id)
    # Use the same response for missing and non-owned posts to avoid post enumeration.
    if post is None or post.author_id != user.id:
        raise HTTPException(status_code=404, detail="Post not found.")
    analysis_limiter.check(user.id)

    # Match GET /comments: comments from accounts blocked in either direction are excluded.
    visible_users = blocked_user_ids(db, user.id)
    condition = (Comment.post_id == post.id, Comment.author_id.not_in(visible_users))
    total = db.scalar(select(func.count(Comment.id)).where(*condition)) or 0
    comments = list(
        db.scalars(
            select(Comment)
            .options(joinedload(Comment.author))
            .where(*condition)
            .order_by(Comment.created_at.asc(), Comment.id.asc())
            .limit(MAX_COMMENTS_PER_REQUEST)
        ).unique().all()
    )

    try:
        results = service.analyze_batch([comment.body for comment in comments]) if comments else []
    except Exception:
        raise HTTPException(status_code=503, detail="Comment analysis is temporarily unavailable.") from None
    if len(results) != len(comments):
        raise HTTPException(status_code=503, detail="Comment analysis is temporarily unavailable.")

    counts = {label: 0 for label in LABELS}
    items: list[CommentSentimentItem] = []
    for comment, result in zip(comments, results, strict=True):
        label = result.get("label") if isinstance(result, dict) else None
        if label not in counts:
            raise HTTPException(status_code=503, detail="Comment analysis is temporarily unavailable.")
        counts[label] += 1
        items.append(
            CommentSentimentItem(
                comment_id=comment.id,
                author_id=comment.author.id,
                username=comment.author.username,
                display_name=comment.author.display_name,
                body=comment.body,
                created_at=comment.created_at,
                sentiment=label,
            )
        )

    analyzed = len(items)
    distribution = {
        label: SentimentDistributionItem(
            count=counts[label],
            percentage=round(counts[label] * 100 / analyzed, 1) if analyzed else 0.0,
        )
        for label in LABELS
    }
    complete = total <= MAX_COMMENTS_PER_REQUEST
    if not analyzed:
        summary = "No eligible comments are available to analyze."
    else:
        max_count = max(counts.values())
        leaders = [label for label in LABELS if counts[label] == max_count]
        selection = "selected comments" if complete else "oldest 500 eligible comments"
        count_word = "comment" if max_count == 1 else "comments"
        if len(leaders) == 1:
            summary = f"Among the {analyzed} {selection}, the largest sentiment group was {leaders[0]} ({max_count} {count_word})."
        else:
            groups = ", ".join(leaders)
            summary = f"Among the {analyzed} {selection}, the largest groups were tied across {groups} ({max_count} {count_word} each)."

    response.headers["Cache-Control"] = "private, no-store"
    response.headers["Vary"] = "Cookie"
    return CommentPilotResponse(
        post_id=post.id,
        total_eligible_comments=total,
        analyzed_comments=analyzed,
        distribution=distribution,
        comments=items,
        engine="VADER",
        engine_version=service.engine_info["engine_version"],
        complete=complete,
        selection_method=None if complete else ORDERING,
        summary=summary,
    )
