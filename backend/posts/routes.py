from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, Request, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.auth.dependencies import get_current_user
from backend.auth.security import enforce_csrf
from backend.database.config import get_db
from backend.models import Comment, Like, Post, User
from backend.posts.schemas import (
    CAPTION_MAX_LENGTH,
    CaptionUpdate,
    PostAuthor,
    PostDeleted,
    PostPage,
    PostView,
    clean_caption,
)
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
PageLimit = Annotated[int, Query(ge=1, le=50)]
PageOffset = Annotated[int, Query(ge=0, le=1_000_000)]


def get_owned_post(db: Session, user_id: int, post_id: int) -> Post:
    post = db.scalar(select(Post).where(Post.id == post_id, Post.author_id == user_id))
    if post is None:
        # Treat non-owned records as missing so the endpoint does not disclose them.
        raise HTTPException(status_code=404, detail="Post not found.")
    return post


def post_view(post: Post, db: Session) -> PostView:
    like_count = db.scalar(select(func.count(Like.id)).where(Like.post_id == post.id)) or 0
    comment_count = db.scalar(select(func.count(Comment.id)).where(Comment.post_id == post.id)) or 0
    return PostView(
        id=post.id,
        author=PostAuthor(
            id=post.author.id,
            username=post.author.username,
            display_name=post.author.display_name,
        ),
        caption=post.caption,
        image_url=f"/api/posts/{post.id}/image",
        created_at=post.created_at,
        like_count=like_count,
        comment_count=comment_count,
    )


def page_posts(db: Session, user: User, limit: int, offset: int) -> PostPage:
    # Follow and privacy permissions are not implemented: only the signed-in
    # user's own posts are visible in this real feed.
    condition = Post.author_id == user.id
    total = db.scalar(select(func.count(Post.id)).where(condition)) or 0
    posts = list(
        db.scalars(
            select(Post)
            .where(condition)
            .order_by(Post.created_at.desc(), Post.id.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )
    items = [post_view(post, db) for post in posts]
    return PostPage(items=items, total=total, limit=limit, offset=offset, has_more=offset + len(items) < total)


@router.post("", response_model=PostView, status_code=status.HTTP_201_CREATED)
async def create_post(
    request: Request,
    response: Response,
    db: DbSession,
    file: UploadFile = File(...),
    caption: str = Form(default="", max_length=CAPTION_MAX_LENGTH),
    csrf_header: CsrfHeader = None,
    user: User = Depends(get_current_user),
) -> PostView:
    enforce_csrf(request, csrf_header)
    try:
        normalized_caption = clean_caption(caption)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    raw = await file.read(MAX_IMAGE_BYTES + 1)
    await file.close()
    try:
        contents, suffix, _media_type = sanitize_image(raw)
    except InvalidProfileImage as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None

    try:
        filename = store_image(contents, suffix, category="post")
    except OSError:
        raise HTTPException(status_code=500, detail="Could not store the post image.") from None
    post = Post(author_id=user.id, image_path=filename, caption=normalized_caption)
    try:
        db.add(post)
        db.commit()
    except Exception:
        db.rollback()
        remove_stored_image(filename, category="post")
        raise HTTPException(status_code=500, detail="Could not publish the post.") from None
    db.refresh(post)
    response.headers["Cache-Control"] = "private, no-store"
    return post_view(post, db)


@router.get("/feed", response_model=PostPage)
def home_feed(
    response: Response,
    db: DbSession,
    limit: PageLimit = 12,
    offset: PageOffset = 0,
    user: User = Depends(get_current_user),
) -> PostPage:
    response.headers["Cache-Control"] = "private, no-store"
    return page_posts(db, user, limit, offset)


@router.get("/me", response_model=PostPage)
def current_user_posts(
    response: Response,
    db: DbSession,
    limit: PageLimit = 12,
    offset: PageOffset = 0,
    user: User = Depends(get_current_user),
) -> PostPage:
    response.headers["Cache-Control"] = "private, no-store"
    return page_posts(db, user, limit, offset)


@router.get("/{post_id}/image")
def get_post_image(post_id: int, db: DbSession, user: User = Depends(get_current_user)) -> FileResponse:
    post = get_owned_post(db, user.id, post_id)
    path = resolve_stored_image(post.image_path, category="post")
    if path is None or not path.is_file():
        raise HTTPException(status_code=404, detail="Post image not found.")
    media_type = {".jpg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}[path.suffix]
    return FileResponse(
        path,
        media_type=media_type,
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.get("/{post_id}", response_model=PostView)
def get_post(
    post_id: int,
    response: Response,
    db: DbSession,
    user: User = Depends(get_current_user),
) -> PostView:
    response.headers["Cache-Control"] = "private, no-store"
    return post_view(get_owned_post(db, user.id, post_id), db)


@router.patch("/{post_id}", response_model=PostView)
def edit_post_caption(
    post_id: int,
    payload: CaptionUpdate,
    request: Request,
    response: Response,
    db: DbSession,
    csrf_header: CsrfHeader = None,
    user: User = Depends(get_current_user),
) -> PostView:
    enforce_csrf(request, csrf_header)
    post = get_owned_post(db, user.id, post_id)
    post.caption = payload.caption
    try:
        db.commit()
        db.refresh(post)
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Could not update the post.") from None
    response.headers["Cache-Control"] = "private, no-store"
    return post_view(post, db)


@router.delete("/{post_id}", response_model=PostDeleted)
def delete_post(
    post_id: int,
    request: Request,
    response: Response,
    db: DbSession,
    csrf_header: CsrfHeader = None,
    user: User = Depends(get_current_user),
) -> PostDeleted:
    enforce_csrf(request, csrf_header)
    post = get_owned_post(db, user.id, post_id)
    filename = post.image_path
    try:
        db.delete(post)
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Could not delete the post.") from None
    remove_stored_image(filename, category="post")
    response.headers["Cache-Control"] = "private, no-store"
    return PostDeleted(deleted=True)
