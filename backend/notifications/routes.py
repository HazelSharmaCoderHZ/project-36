from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.access import can_view_post, is_blocked_between
from backend.auth.dependencies import get_current_user
from backend.auth.security import enforce_csrf
from backend.database.config import get_db
from backend.models import Follow, Notification, User
from backend.notifications.schemas import NotificationActor, NotificationPage, NotificationView, ReadResult, UnreadCount

router = APIRouter()
DbSession = Annotated[Session, Depends(get_db)]
CsrfHeader = Annotated[str | None, Header(alias="X-CSRF-Token")]
Limit = Annotated[int, Query(ge=1, le=50)]
Offset = Annotated[int, Query(ge=0, le=100_000)]


def visible(db: Session, item: Notification, recipient_id: int) -> bool:
    if item.recipient_id != recipient_id or is_blocked_between(db, recipient_id, item.actor_id):
        return False
    if item.type in {"like", "comment"}:
        if item.post is None or not can_view_post(db, recipient_id, item.post):
            return False
        if item.type == "like" and item.like is None:
            return False
        if item.type == "comment" and item.comment is None:
            return False
    if item.type in {"follow_request", "follow_accepted", "new_follower"}:
        if item.follow is None:
            return False
        if item.type == "follow_request" and item.follow.state != "pending":
            return False
        if item.type in {"follow_accepted", "new_follower"} and item.follow.state != "accepted":
            return False
    return True


def notification_view(item: Notification) -> NotificationView:
    preview = None
    if item.type == "comment" and item.comment is not None:
        preview = item.comment.body[:140]
    elif item.post is not None and item.post.caption:
        preview = item.post.caption[:140]
    return NotificationView(
        id=item.id,
        type=item.type,
        actor=NotificationActor(
            id=item.actor.id,
            username=item.actor.username,
            display_name=item.actor.display_name,
            has_profile_picture=bool(item.actor.avatar_path),
        ),
        post_id=item.post_id,
        comment_preview=preview,
        created_at=item.created_at,
        is_read=item.is_read,
    )


def load_visible(db: Session, recipient_id: int) -> list[Notification]:
    entries = list(db.scalars(
        select(Notification)
        .where(Notification.recipient_id == recipient_id)
        .options(joinedload(Notification.actor), joinedload(Notification.post), joinedload(Notification.comment), joinedload(Notification.like), joinedload(Notification.follow))
        .order_by(Notification.created_at.desc(), Notification.id.desc())
    ).unique().all())
    return [entry for entry in entries if visible(db, entry, recipient_id)]


@router.get("", response_model=NotificationPage)
def get_notifications(response: Response, db: DbSession, limit: Limit = 20, offset: Offset = 0, user: User = Depends(get_current_user)) -> NotificationPage:
    entries = load_visible(db, user.id)
    page = entries[offset:offset + limit]
    response.headers["Cache-Control"] = "private, no-store"
    return NotificationPage(items=[notification_view(row) for row in page], total=len(entries), limit=limit, offset=offset, has_more=offset + len(page) < len(entries))


@router.get("/unread-count", response_model=UnreadCount)
def get_unread_count(response: Response, db: DbSession, user: User = Depends(get_current_user)) -> UnreadCount:
    response.headers["Cache-Control"] = "private, no-store"
    return UnreadCount(count=sum(not item.is_read for item in load_visible(db, user.id)))


@router.patch("/read-all", response_model=ReadResult)
def mark_all_read(request: Request, response: Response, db: DbSession, csrf: CsrfHeader = None, user: User = Depends(get_current_user)) -> ReadResult:
    enforce_csrf(request, csrf)
    for item in load_visible(db, user.id):
        item.is_read = True
    db.commit()
    response.headers["Cache-Control"] = "private, no-store"
    return ReadResult(updated=True)


@router.patch("/{notification_id}/read", response_model=ReadResult)
def mark_read(notification_id: int, request: Request, response: Response, db: DbSession, csrf: CsrfHeader = None, user: User = Depends(get_current_user)) -> ReadResult:
    enforce_csrf(request, csrf)
    item = db.scalar(
        select(Notification)
        .where(Notification.id == notification_id, Notification.recipient_id == user.id)
        .options(joinedload(Notification.actor), joinedload(Notification.post), joinedload(Notification.comment), joinedload(Notification.like), joinedload(Notification.follow))
    )
    if item is None or not visible(db, item, user.id):
        raise HTTPException(status_code=404, detail="Notification not found.")
    item.is_read = True
    db.commit()
    response.headers["Cache-Control"] = "private, no-store"
    return ReadResult(updated=True)
