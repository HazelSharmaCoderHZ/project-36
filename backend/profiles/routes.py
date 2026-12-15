import os
from typing import Annotated

from fastapi import APIRouter, Depends, File, Header, HTTPException, Request, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.auth.dependencies import get_current_user
from backend.auth.security import enforce_csrf
from backend.database.config import get_db
from backend.access import blocked_user_ids, can_view_user, is_blocked_between
from backend.models import Follow, Post, User
from backend.profiles.schemas import ProfileUpdate, ProfileView
from backend.profiles.storage import (
    InvalidProfileImage,
    MAX_IMAGE_BYTES,
    remove_stored_image,
    resolve_stored_image,
    sanitize_image,
    store_image,
)

router = APIRouter()
DbSession = Annotated[Session, Depends(get_db)]
CsrfHeader = Annotated[str | None, Header(alias="X-CSRF-Token")]


def profile_view(user: User, db: Session, viewer_id: int | None = None) -> ProfileView:
    post_count = db.scalar(select(func.count(Post.id)).where(Post.author_id == user.id)) or 0
    blocked_ids = blocked_user_ids(db, viewer_id if viewer_id is not None else user.id)
    follower_count = db.scalar(
        select(func.count(Follow.id)).where(
            Follow.followed_id == user.id,
            Follow.state == "accepted",
            Follow.follower_id.not_in(blocked_ids),
        )
    ) or 0
    following_count = db.scalar(
        select(func.count(Follow.id)).where(
            Follow.follower_id == user.id,
            Follow.state == "accepted",
            Follow.followed_id.not_in(blocked_ids),
        )
    ) or 0
    viewer_id = user.id if viewer_id is None else viewer_id
    relationship = "self" if viewer_id == user.id else "none"
    if viewer_id != user.id:
        relation = db.scalar(select(Follow).where(Follow.follower_id == viewer_id, Follow.followed_id == user.id))
        relationship = relation.state if relation else "none"
    return ProfileView(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        bio=user.bio,
        created_at=user.created_at,
        post_count=post_count,
        follower_count=follower_count,
        following_count=following_count,
        has_profile_picture=bool(user.avatar_path),
        is_private=user.is_private,
        relationship_status=relationship,
    )


@router.get("/me", response_model=ProfileView)
def get_profile(response: Response, db: DbSession, user: User = Depends(get_current_user)) -> ProfileView:
    response.headers["Cache-Control"] = "private, no-store"
    return profile_view(user, db)


@router.get("/users/{user_id}", response_model=ProfileView)
def get_authorized_profile(user_id: int, response: Response, db: DbSession, viewer: User = Depends(get_current_user)) -> ProfileView:
    target = db.get(User, user_id)
    local_preview = os.getenv("APP_ENV", "development").casefold() != "production" and os.getenv("VIBLY_ENABLE_LOCAL_TEST_SEARCH", "false").casefold() == "true"
    if target is None or is_blocked_between(db, viewer.id, target.id) or (not can_view_user(db, viewer.id, target.id) and not local_preview):
        raise HTTPException(status_code=404, detail="Account not found.")
    response.headers["Cache-Control"] = "private, no-store"
    return profile_view(target, db, viewer.id)


@router.patch("/me", response_model=ProfileView)
def update_profile(
    payload: ProfileUpdate,
    request: Request,
    response: Response,
    db: DbSession,
    csrf_header: CsrfHeader = None,
    user: User = Depends(get_current_user),
) -> ProfileView:
    enforce_csrf(request, csrf_header)
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="Provide a display name or biography to update.")
    for field, value in changes.items():
        setattr(user, field, value)
    db.commit()
    db.refresh(user)
    response.headers["Cache-Control"] = "private, no-store"
    return profile_view(user, db)


@router.put("/picture", response_model=ProfileView)
async def upload_profile_picture(
    request: Request,
    response: Response,
    db: DbSession,
    file: UploadFile = File(...),
    csrf_header: CsrfHeader = None,
    user: User = Depends(get_current_user),
) -> ProfileView:
    enforce_csrf(request, csrf_header)
    raw = await file.read(MAX_IMAGE_BYTES + 1)
    await file.close()
    try:
        contents, suffix, _media_type = sanitize_image(raw)
    except InvalidProfileImage as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None

    new_filename = store_image(contents, suffix)
    old_filename = user.avatar_path
    try:
        user.avatar_path = new_filename
        db.commit()
        db.refresh(user)
    except Exception:
        db.rollback()
        remove_stored_image(new_filename)
        raise HTTPException(status_code=500, detail="Could not save the profile picture.") from None
    remove_stored_image(old_filename)
    response.headers["Cache-Control"] = "private, no-store"
    return profile_view(user, db)


@router.get("/picture")
def get_profile_picture(user: User = Depends(get_current_user)) -> FileResponse:
    path = resolve_stored_image(user.avatar_path)
    if path is None or not path.is_file():
        raise HTTPException(status_code=404, detail="Profile picture not found.")
    media_type = {".jpg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}[path.suffix]
    return FileResponse(
        path,
        media_type=media_type,
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.get("/users/{user_id}/picture")
def get_authorized_profile_picture(user_id: int, db: DbSession, viewer: User = Depends(get_current_user)) -> FileResponse:
    target = db.get(User, user_id)
    local_preview = os.getenv("APP_ENV", "development").casefold() != "production" and os.getenv("VIBLY_ENABLE_LOCAL_TEST_SEARCH", "false").casefold() == "true"
    if target is None or is_blocked_between(db, viewer.id, target.id) or (not can_view_user(db, viewer.id, target.id) and not local_preview):
        raise HTTPException(status_code=404, detail="Profile picture not found.")
    path = resolve_stored_image(target.avatar_path)
    if path is None or not path.is_file():
        raise HTTPException(status_code=404, detail="Profile picture not found.")
    media_type = {".jpg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}[path.suffix]
    return FileResponse(path, media_type=media_type, headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


@router.delete("/picture", response_model=ProfileView)
def delete_profile_picture(
    request: Request,
    response: Response,
    db: DbSession,
    csrf_header: CsrfHeader = None,
    user: User = Depends(get_current_user),
) -> ProfileView:
    enforce_csrf(request, csrf_header)
    old_filename = user.avatar_path
    user.avatar_path = None
    db.commit()
    db.refresh(user)
    remove_stored_image(old_filename)
    response.headers["Cache-Control"] = "private, no-store"
    return profile_view(user, db)
