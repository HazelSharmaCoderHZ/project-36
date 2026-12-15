import os
import threading
import time
from collections import defaultdict, deque
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.access import can_view_user, is_blocked_between
from backend.auth.dependencies import get_current_user
from backend.auth.security import enforce_csrf
from backend.database.config import get_db
from backend.models import Block, Follow, User
from backend.notifications.events import add_notification
from backend.social.schemas import AccountPage, AccountSummary, BlockView, FollowRequestPage, FollowRequestView, RelationshipView

router = APIRouter()
DbSession = Annotated[Session, Depends(get_db)]
CsrfHeader = Annotated[str | None, Header(alias="X-CSRF-Token")]
Limit = Annotated[int, Query(ge=1, le=50)]
Offset = Annotated[int, Query(ge=0, le=100_000)]


class SearchRateLimit:
    def __init__(self):
        self._events: dict[int, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, user_id: int):
        now = time.monotonic()
        with self._lock:
            events = self._events[user_id]
            while events and now - events[0] >= 60:
                events.popleft()
            if len(events) >= 30:
                raise HTTPException(status_code=429, detail="Search limit reached. Try again shortly.", headers={"Retry-After": "60"})
            events.append(now)


search_limiter = SearchRateLimit()


def _safe_target(db: Session, target_id: int, viewer: User) -> User:
    target = db.get(User, target_id)
    if target is None or target.id == viewer.id or is_blocked_between(db, viewer.id, target_id):
        raise HTTPException(status_code=404, detail="Account not found.")
    return target


def _existing_non_self_target(db: Session, target_id: int, viewer: User) -> User:
    target = db.get(User, target_id)
    if target is None or target.id == viewer.id:
        raise HTTPException(status_code=404, detail="Account not found.")
    return target


def _relationship(db: Session, viewer_id: int, target_id: int) -> Follow | None:
    return db.scalar(select(Follow).where(Follow.follower_id == viewer_id, Follow.followed_id == target_id))


def _relationship_result(target_id: int, relationship: Follow | None) -> RelationshipView:
    return RelationshipView(user_id=target_id, state=relationship.state if relationship else "none")


@router.get("/search", response_model=AccountPage)
def search_accounts(
    response: Response,
    db: DbSession,
    q: str = Query(min_length=2, max_length=40),
    limit: Limit = 20,
    offset: Offset = 0,
    user: User = Depends(get_current_user),
) -> AccountPage:
    if os.getenv("APP_ENV", "development").casefold() == "production" or os.getenv("VIBLY_ENABLE_LOCAL_TEST_SEARCH", "false").casefold() != "true":
        raise HTTPException(status_code=404, detail="Local test-account search is disabled.")
    search_limiter.check(user.id)
    term = q.strip()
    if len(term) < 2 or any(ord(char) < 32 for char in term):
        raise HTTPException(status_code=422, detail="Search must contain at least two visible characters.")
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    condition = (
        (User.id != user.id)
        & (or_(User.username.ilike(f"%{escaped}%", escape="\\"), User.display_name.ilike(f"%{escaped}%", escape="\\")))
    )
    blocked_ids = select(Block.blocked_id).where(Block.blocker_id == user.id).union(
        select(Block.blocker_id).where(Block.blocked_id == user.id)
    )
    condition = condition & User.id.not_in(blocked_ids)
    total = db.scalar(select(func.count(User.id)).where(condition)) or 0
    rows = list(db.scalars(select(User).where(condition).order_by(User.username).offset(offset).limit(limit)).all())
    items = []
    for row in rows:
        relation = _relationship(db, user.id, row.id)
        items.append(AccountSummary(id=row.id, username=row.username, display_name=row.display_name, relationship_status=relation.state if relation else "none"))
    response.headers["Cache-Control"] = "private, no-store"
    return AccountPage(items=items, total=total, limit=limit, offset=offset, has_more=offset + len(rows) < total)


@router.put("/follows/{target_id}", response_model=RelationshipView)
def request_follow(target_id: int, request: Request, response: Response, db: DbSession, csrf: CsrfHeader = None, user: User = Depends(get_current_user)) -> RelationshipView:
    enforce_csrf(request, csrf)
    target = _safe_target(db, target_id, user)
    relationship = _relationship(db, user.id, target_id)
    if relationship is None:
        state = "pending" if target.is_private else "accepted"
        relationship = Follow(follower_id=user.id, followed_id=target_id, state=state)
        db.add(relationship)
        try:
            db.flush()
            add_notification(
                db,
                recipient_id=target_id,
                actor_id=user.id,
                kind="follow_request" if state == "pending" else "new_follower",
                event_key=f"follow-{state}:{relationship.id}",
                follow_id=relationship.id,
            )
            db.commit()
            db.refresh(relationship)
        except IntegrityError:
            db.rollback()
            relationship = _relationship(db, user.id, target_id)
            if relationship is None:
                raise HTTPException(status_code=409, detail="Could not create the follow request.") from None
        except Exception:
            db.rollback()
            raise HTTPException(status_code=500, detail="Could not create the follow request.") from None
    response.headers["Cache-Control"] = "private, no-store"
    return _relationship_result(target_id, relationship)


@router.delete("/follows/{target_id}", response_model=RelationshipView)
def remove_follow(target_id: int, request: Request, response: Response, db: DbSession, csrf: CsrfHeader = None, user: User = Depends(get_current_user)) -> RelationshipView:
    enforce_csrf(request, csrf)
    relationship = _relationship(db, user.id, target_id)
    if relationship is not None:
        try:
            db.delete(relationship)
            db.commit()
        except Exception:
            db.rollback()
            raise HTTPException(status_code=500, detail="Could not remove the follow relationship.") from None
    response.headers["Cache-Control"] = "private, no-store"
    return _relationship_result(target_id, None)


def _resolve_incoming(db: Session, target_id: int, current: User, accept: bool) -> RelationshipView:
    relation = db.scalar(select(Follow).where(Follow.follower_id == target_id, Follow.followed_id == current.id, Follow.state == "pending"))
    if relation is None:
        raise HTTPException(status_code=404, detail="Follow request not found.")
    if is_blocked_between(db, current.id, target_id):
        db.delete(relation)
        try:
            db.commit()
        except Exception:
            db.rollback()
            raise HTTPException(status_code=500, detail="Could not resolve the follow request.") from None
        raise HTTPException(status_code=404, detail="Follow request not found.")
    if accept:
        relation.state = "accepted"
        try:
            add_notification(db, recipient_id=target_id, actor_id=current.id, kind="follow_accepted", event_key=f"follow-accepted:{relation.id}", follow_id=relation.id)
            add_notification(db, recipient_id=current.id, actor_id=target_id, kind="new_follower", event_key=f"new-follower:{relation.id}", follow_id=relation.id)
            db.commit()
        except Exception:
            db.rollback()
            raise HTTPException(status_code=500, detail="Could not accept the follow request.") from None
        return RelationshipView(user_id=target_id, state="accepted")
    db.delete(relation)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Could not decline the follow request.") from None
    return RelationshipView(user_id=target_id, state="none")


@router.post("/follows/{target_id}/accept", response_model=RelationshipView)
def accept_follow(target_id: int, request: Request, response: Response, db: DbSession, csrf: CsrfHeader = None, user: User = Depends(get_current_user)) -> RelationshipView:
    enforce_csrf(request, csrf)
    result = _resolve_incoming(db, target_id, user, True)
    response.headers["Cache-Control"] = "private, no-store"
    return result


@router.post("/follows/{target_id}/decline", response_model=RelationshipView)
def decline_follow(target_id: int, request: Request, response: Response, db: DbSession, csrf: CsrfHeader = None, user: User = Depends(get_current_user)) -> RelationshipView:
    enforce_csrf(request, csrf)
    result = _resolve_incoming(db, target_id, user, False)
    response.headers["Cache-Control"] = "private, no-store"
    return result


@router.delete("/followers/{follower_id}", response_model=RelationshipView)
def remove_follower(follower_id: int, request: Request, response: Response, db: DbSession, csrf: CsrfHeader = None, user: User = Depends(get_current_user)) -> RelationshipView:
    enforce_csrf(request, csrf)
    relation = db.scalar(select(Follow).where(Follow.follower_id == follower_id, Follow.followed_id == user.id))
    if relation is not None:
        try:
            db.delete(relation)
            db.commit()
        except Exception:
            db.rollback()
            raise HTTPException(status_code=500, detail="Could not remove the follower.") from None
    response.headers["Cache-Control"] = "private, no-store"
    return _relationship_result(follower_id, None)


@router.get("/requests", response_model=FollowRequestPage)
def incoming_requests(response: Response, db: DbSession, limit: Limit = 20, offset: Offset = 0, user: User = Depends(get_current_user)) -> FollowRequestPage:
    condition = (Follow.followed_id == user.id) & (Follow.state == "pending")
    blocked = select(Block.blocker_id).where(Block.blocked_id == user.id).union(select(Block.blocked_id).where(Block.blocker_id == user.id))
    condition = condition & Follow.follower_id.not_in(blocked)
    total = db.scalar(select(func.count(Follow.id)).where(condition)) or 0
    rows = list(db.scalars(select(Follow).where(condition).order_by(Follow.created_at.desc(), Follow.id.desc()).offset(offset).limit(limit)).all())
    response.headers["Cache-Control"] = "private, no-store"
    items = []
    for row in rows:
        relation = _relationship(db, user.id, row.follower_id)
        summary = AccountSummary(id=row.follower.id, username=row.follower.username, display_name=row.follower.display_name, relationship_status=relation.state if relation else "none")
        items.append(FollowRequestView(id=row.id, user=summary, created_at=row.created_at))
    return FollowRequestPage(items=items, total=total, limit=limit, offset=offset, has_more=offset + len(items) < total)


@router.get("/blocks", response_model=AccountPage)
def blocked_accounts(response: Response, db: DbSession, limit: Limit = 20, offset: Offset = 0, user: User = Depends(get_current_user)) -> AccountPage:
    condition = Block.blocker_id == user.id
    total = db.scalar(select(func.count(Block.id)).where(condition)) or 0
    ids = list(db.scalars(select(Block.blocked_id).where(condition).order_by(Block.created_at.desc(), Block.id.desc()).offset(offset).limit(limit)).all())
    rows = list(db.scalars(select(User).where(User.id.in_(ids))).all())
    by_id = {row.id: row for row in rows}
    items = [AccountSummary(id=by_id[user_id].id, username=by_id[user_id].username, display_name=by_id[user_id].display_name) for user_id in ids if user_id in by_id]
    response.headers["Cache-Control"] = "private, no-store"
    return AccountPage(items=items, total=total, limit=limit, offset=offset, has_more=offset + len(items) < total)


def _account_list(response: Response, db: Session, profile_id: int, direction: str, limit: int, offset: int, viewer: User) -> AccountPage:
    if not can_view_user(db, viewer.id, profile_id):
        raise HTTPException(status_code=404, detail="Account not found.")
    if direction == "followers":
        condition = (Follow.followed_id == profile_id) & (Follow.state == "accepted")
        target_column = Follow.follower_id
    else:
        condition = (Follow.follower_id == profile_id) & (Follow.state == "accepted")
        target_column = Follow.followed_id
    blocked_ids = select(Block.blocker_id).where(Block.blocked_id == viewer.id).union(select(Block.blocked_id).where(Block.blocker_id == viewer.id))
    condition = condition & target_column.not_in(blocked_ids)
    total = db.scalar(select(func.count(Follow.id)).where(condition)) or 0
    ids = list(db.scalars(select(target_column).where(condition).order_by(target_column).offset(offset).limit(limit)).all())
    rows = list(db.scalars(select(User).where(User.id.in_(ids)).order_by(User.username)).all())
    response.headers["Cache-Control"] = "private, no-store"
    items = []
    for row in rows:
        relation = _relationship(db, viewer.id, row.id)
        items.append(AccountSummary(id=row.id, username=row.username, display_name=row.display_name, relationship_status=relation.state if relation else "none"))
    return AccountPage(items=items, total=total, limit=limit, offset=offset, has_more=offset + len(rows) < total)


@router.get("/users/{profile_id}/followers", response_model=AccountPage)
def followers(profile_id: int, response: Response, db: DbSession, limit: Limit = 20, offset: Offset = 0, user: User = Depends(get_current_user)) -> AccountPage:
    return _account_list(response, db, profile_id, "followers", limit, offset, user)


@router.get("/users/{profile_id}/following", response_model=AccountPage)
def following(profile_id: int, response: Response, db: DbSession, limit: Limit = 20, offset: Offset = 0, user: User = Depends(get_current_user)) -> AccountPage:
    return _account_list(response, db, profile_id, "following", limit, offset, user)


@router.get("/users/{target_id}/relationship", response_model=RelationshipView)
def relationship(target_id: int, response: Response, db: DbSession, user: User = Depends(get_current_user)) -> RelationshipView:
    _safe_target(db, target_id, user)
    response.headers["Cache-Control"] = "private, no-store"
    return _relationship_result(target_id, _relationship(db, user.id, target_id))


@router.put("/users/{target_id}/block", response_model=BlockView)
def block_user(target_id: int, request: Request, response: Response, db: DbSession, csrf: CsrfHeader = None, user: User = Depends(get_current_user)) -> BlockView:
    enforce_csrf(request, csrf)
    _existing_non_self_target(db, target_id, user)
    existing = db.scalar(select(Block).where(Block.blocker_id == user.id, Block.blocked_id == target_id))
    if existing is None:
        db.add(Block(blocker_id=user.id, blocked_id=target_id))
        for relation in db.scalars(select(Follow).where(or_((Follow.follower_id == user.id) & (Follow.followed_id == target_id), (Follow.follower_id == target_id) & (Follow.followed_id == user.id)))).all():
            db.delete(relation)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            if db.scalar(select(Block.id).where(Block.blocker_id == user.id, Block.blocked_id == target_id)) is None:
                raise HTTPException(status_code=500, detail="Could not block the account.") from None
        except Exception:
            db.rollback()
            raise HTTPException(status_code=500, detail="Could not block the account.") from None
    response.headers["Cache-Control"] = "private, no-store"
    return BlockView(blocked=True)


@router.delete("/users/{target_id}/block", response_model=BlockView)
def unblock_user(target_id: int, request: Request, response: Response, db: DbSession, csrf: CsrfHeader = None, user: User = Depends(get_current_user)) -> BlockView:
    enforce_csrf(request, csrf)
    existing = db.scalar(select(Block).where(Block.blocker_id == user.id, Block.blocked_id == target_id))
    if existing is not None:
        try:
            db.delete(existing)
            db.commit()
        except Exception:
            db.rollback()
            raise HTTPException(status_code=500, detail="Could not unblock the account.") from None
    response.headers["Cache-Control"] = "private, no-store"
    return BlockView(blocked=False)
