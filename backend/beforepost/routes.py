import threading
import time
from collections import defaultdict, deque
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from ml.sentiment_service import SentimentInputError, SentimentService

from backend.auth.dependencies import get_current_user
from backend.auth.security import enforce_csrf
from backend.beforepost.schemas import BeforePostRequest, BeforePostResponse
from backend.models import User

router = APIRouter()
CsrfHeader = Annotated[str | None, Header(alias="X-CSRF-Token")]
WINDOW_SECONDS = 60
REQUEST_LIMIT = 20
EXPLANATION = (
    "Automated analysis of sentiment cues in this caption; it does not predict "
    "how readers will react. Scores are not probabilities or confidence."
)


class AnalysisRateLimiter:
    """Small process-local sliding window keyed by authenticated account ID."""

    def __init__(self, limit: int = REQUEST_LIMIT, window_seconds: int = WINDOW_SECONDS) -> None:
        self.limit = limit
        self.window_seconds = window_seconds
        self._events: dict[int, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, user_id: int, now: float | None = None) -> None:
        current = time.monotonic() if now is None else now
        with self._lock:
            for account_id in list(self._events):
                events = self._events[account_id]
                while events and current - events[0] >= self.window_seconds:
                    events.popleft()
                if not events:
                    self._events.pop(account_id, None)
            events = self._events[user_id]
            if len(events) >= self.limit:
                raise HTTPException(
                    status_code=429,
                    detail="Caption analysis limit reached. Try again shortly.",
                    headers={"Retry-After": str(self.window_seconds)},
                )
            events.append(current)

    def clear(self) -> None:
        with self._lock:
            self._events.clear()


analysis_limiter = AnalysisRateLimiter()
_service: SentimentService | None = None
_service_lock = threading.Lock()


def get_sentiment_service() -> SentimentService:
    global _service
    if _service is None:
        with _service_lock:
            if _service is None:
                _service = SentimentService()
    return _service


@router.post("/analyze", response_model=BeforePostResponse)
def analyze_caption(
    payload: BeforePostRequest,
    request: Request,
    response: Response,
    csrf: CsrfHeader = None,
    user: User = Depends(get_current_user),
    service: SentimentService = Depends(get_sentiment_service),
) -> BeforePostResponse:
    enforce_csrf(request, csrf)
    analysis_limiter.check(user.id)
    try:
        result = service.analyze(payload.caption)
    except SentimentInputError:
        raise HTTPException(status_code=422, detail="Caption cannot be analyzed.") from None
    except RuntimeError:
        raise HTTPException(status_code=503, detail="Caption analysis is temporarily unavailable.") from None

    response.headers["Cache-Control"] = "private, no-store"
    return BeforePostResponse(
        label=result["label"],
        compound=result["compound"],
        scores=result["scores"],
        explanation=EXPLANATION,
        engine=result["engine"],
        engine_version=result["engine_version"],
    )
