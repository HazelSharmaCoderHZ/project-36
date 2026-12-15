"""Database-backed access checks shared by profiles and post interactions."""

import os

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.models import Block, Follow, Post, User


def is_blocked_between(db: Session, first_user_id: int, second_user_id: int) -> bool:
    return db.scalar(
        select(Block.id).where(
            ((Block.blocker_id == first_user_id) & (Block.blocked_id == second_user_id))
            | ((Block.blocker_id == second_user_id) & (Block.blocked_id == first_user_id))
        )
    ) is not None


def blocked_user_ids(db: Session, viewer_id: int):
    """Return a SQL selectable of accounts blocked by or blocking the viewer."""
    return select(Block.blocker_id).where(Block.blocked_id == viewer_id).union(
        select(Block.blocked_id).where(Block.blocker_id == viewer_id)
    )


def can_view_user(db: Session, viewer_id: int, owner_id: int) -> bool:
    if viewer_id == owner_id:
        return True
    if is_blocked_between(db, viewer_id, owner_id):
        return False
    accepted = db.scalar(
        select(Follow.id).where(
            Follow.follower_id == viewer_id,
            Follow.followed_id == owner_id,
            Follow.state == "accepted",
        )
    ) is not None
    if accepted:
        return True
    owner = db.get(User, owner_id)
    local_public_access = (
        owner is not None and not owner.is_private
        and os.getenv("APP_ENV", "development").casefold() != "production"
        and os.getenv("VIBLY_ENABLE_LOCAL_TEST_SEARCH", "false").casefold() == "true"
    )
    return local_public_access


def can_view_post(db: Session, viewer_id: int, post: Post) -> bool:
    return can_view_user(db, viewer_id, post.author_id)


def require_viewable_post(db: Session, viewer_id: int, post_id: int) -> Post:
    post = db.get(Post, post_id)
    if post is None or not can_view_post(db, viewer_id, post):
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="Post not found.")
    return post


def accepted_followed_ids(db: Session, viewer_id: int) -> list[int]:
    followed = list(
        db.scalars(
            select(Follow.followed_id).where(
                Follow.follower_id == viewer_id,
                Follow.state == "accepted",
            )
        ).all()
    )
    return [user_id for user_id in followed if not is_blocked_between(db, viewer_id, user_id)]
