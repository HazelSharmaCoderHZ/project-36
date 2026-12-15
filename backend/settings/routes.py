from typing import Annotated
import os

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.auth.dependencies import get_current_user
from backend.auth.security import enforce_csrf
from backend.database.config import get_db
from backend.models import Follow, User
from backend.notifications.events import add_notification
from backend.settings.schemas import PrivacySettingsUpdate, PrivacySettingsView

router = APIRouter()
DbSession = Annotated[Session, Depends(get_db)]
CsrfHeader = Annotated[str | None, Header(alias="X-CSRF-Token")]


def settings_view(user: User) -> PrivacySettingsView:
    can_make_public = os.getenv("APP_ENV", "development").casefold() != "production" and os.getenv("VIBLY_ENABLE_LOCAL_TEST_SEARCH", "false").casefold() == "true"
    return PrivacySettingsView(is_private=user.is_private, can_make_public=can_make_public, comment_permission=user.comment_permission)


@router.get("/privacy", response_model=PrivacySettingsView)
def get_privacy_settings(response: Response, db: DbSession, user: User = Depends(get_current_user)) -> PrivacySettingsView:
    response.headers["Cache-Control"] = "private, no-store"
    return settings_view(db.get(User, user.id))


@router.patch("/privacy", response_model=PrivacySettingsView)
def update_privacy_settings(payload: PrivacySettingsUpdate, request: Request, response: Response, db: DbSession, csrf: CsrfHeader = None, user: User = Depends(get_current_user)) -> PrivacySettingsView:
    enforce_csrf(request, csrf)
    if not payload.model_fields_set:
        raise HTTPException(status_code=422, detail="Provide at least one setting to update.")
    current = db.get(User, user.id)
    if payload.is_private is not None:
        if payload.is_private is False and not settings_view(user).can_make_public:
            raise HTTPException(status_code=403, detail="Public accounts are not available in this environment.")
        was_private = current.is_private
        current.is_private = payload.is_private
        if was_private and not current.is_private:
            pending = list(db.scalars(select(Follow).where(Follow.followed_id == current.id, Follow.state == "pending")).all())
            for relation in pending:
                relation.state = "accepted"
                add_notification(db, recipient_id=relation.follower_id, actor_id=current.id, kind="follow_accepted", event_key=f"follow-accepted:{relation.id}", follow_id=relation.id)
                add_notification(db, recipient_id=current.id, actor_id=relation.follower_id, kind="new_follower", event_key=f"new-follower:{relation.id}", follow_id=relation.id)
    if payload.comment_permission is not None:
        current.comment_permission = payload.comment_permission
    try:
        db.commit()
        db.refresh(current)
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Could not update privacy settings.") from None
    response.headers["Cache-Control"] = "private, no-store"
    return settings_view(current)
