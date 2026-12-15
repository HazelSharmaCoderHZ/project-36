import os
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, Request, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.access import accepted_followed_ids, blocked_user_ids, can_view_post, require_viewable_post
from backend.auth.dependencies import get_current_user
from backend.auth.security import enforce_csrf
from backend.database.config import get_db
from backend.models import Comment, Like, Post, User
from backend.notifications.events import add_notification
from backend.posts.schemas import (
    CAPTION_MAX_LENGTH,
    CaptionUpdate,
    CommentDeleted,
    CommentInput,
    CommentPage,
    CommentView,
    LikeResult,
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


def post_view(post: Post, db: Session, viewer_id: int) -> PostView:
    visible_users = blocked_user_ids(db, viewer_id)
    like_count = db.scalar(select(func.count(Like.id)).where(Like.post_id == post.id, Like.user_id.not_in(visible_users))) or 0
    comment_count = db.scalar(select(func.count(Comment.id)).where(Comment.post_id == post.id, Comment.author_id.not_in(visible_users))) or 0
    liked_by_current_user = db.scalar(
        select(Like.id).where(Like.post_id == post.id, Like.user_id == viewer_id)
    ) is not None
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
        liked_by_current_user=liked_by_current_user,
        can_comment=(post.author_id == viewer_id or post.author.comment_permission == "followers"),
    )


def page_posts(db: Session, user: User, limit: int, offset: int) -> PostPage:
    visible_author_ids = [user.id, *accepted_followed_ids(db, user.id)]
    condition = Post.author_id.in_(visible_author_ids)
    local_public = os.getenv("APP_ENV", "development").casefold() != "production" and os.getenv("VIBLY_ENABLE_LOCAL_TEST_SEARCH", "false").casefold() == "true"
    if local_public:
        condition = or_(condition, Post.author_id.not_in(blocked_user_ids(db, user.id)) & Post.author.has(User.is_private.is_(False)))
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
    items = [post_view(post, db, user.id) for post in posts]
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
    return post_view(post, db, user.id)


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
    return page_user_posts(db, user, limit, offset)


@router.get("/users/{user_id}", response_model=PostPage)
def account_posts(
    user_id: int,
    response: Response,
    db: DbSession,
    limit: PageLimit = 12,
    offset: PageOffset = 0,
    user: User = Depends(get_current_user),
) -> PostPage:
    from backend.access import can_view_user

    if not can_view_user(db, user.id, user_id):
        raise HTTPException(status_code=404, detail="Account not found.")
    owner = db.get(User, user_id)
    page = page_user_posts(db, owner, limit, offset)
    response.headers["Cache-Control"] = "private, no-store"
    return page


def page_user_posts(db: Session, user: User, limit: int, offset: int) -> PostPage:
    condition = Post.author_id == user.id
    total = db.scalar(select(func.count(Post.id)).where(condition)) or 0
    posts = list(db.scalars(select(Post).where(condition).order_by(Post.created_at.desc(), Post.id.desc()).offset(offset).limit(limit)).all())
    items = [post_view(post, db, user.id) for post in posts]
    return PostPage(items=items, total=total, limit=limit, offset=offset, has_more=offset + len(items) < total)


@router.get("/{post_id}/image")
def get_post_image(post_id: int, db: DbSession, user: User = Depends(get_current_user)) -> FileResponse:
    post = require_viewable_post(db, user.id, post_id)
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
    return post_view(require_viewable_post(db, user.id, post_id), db, user.id)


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
    return post_view(post, db, user.id)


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


def like_result(db: Session, post_id: int, user_id: int) -> LikeResult:
    visible_users = blocked_user_ids(db, user_id)
    return LikeResult(
        post_id=post_id,
        like_count=db.scalar(select(func.count(Like.id)).where(Like.post_id == post_id, Like.user_id.not_in(visible_users))) or 0,
        liked_by_current_user=db.scalar(
            select(Like.id).where(Like.post_id == post_id, Like.user_id == user_id)
        ) is not None,
    )


@router.put("/{post_id}/like", response_model=LikeResult)
def like_post(
    post_id: int,
    request: Request,
    response: Response,
    db: DbSession,
    csrf_header: CsrfHeader = None,
    user: User = Depends(get_current_user),
) -> LikeResult:
    enforce_csrf(request, csrf_header)
    post = require_viewable_post(db, user.id, post_id)
    existing = db.scalar(select(Like).where(Like.post_id == post.id, Like.user_id == user.id))
    if existing is None:
        try:
            like = Like(post_id=post.id, user_id=user.id)
            db.add(like)
            db.flush()
            add_notification(db, recipient_id=post.author_id, actor_id=user.id, kind="like", event_key=f"like:{like.id}", post_id=post.id, like_id=like.id)
            db.commit()
        except IntegrityError:
            # The unique constraint makes concurrent/retried likes idempotent.
            db.rollback()
            raced_like = db.scalar(select(Like.id).where(Like.post_id == post.id, Like.user_id == user.id))
            if raced_like is None:
                raise HTTPException(status_code=500, detail="Could not like the post.") from None
        except Exception:
            db.rollback()
            raise HTTPException(status_code=500, detail="Could not like the post.") from None
    response.headers["Cache-Control"] = "private, no-store"
    return like_result(db, post.id, user.id)


@router.delete("/{post_id}/like", response_model=LikeResult)
def unlike_post(
    post_id: int,
    request: Request,
    response: Response,
    db: DbSession,
    csrf_header: CsrfHeader = None,
    user: User = Depends(get_current_user),
) -> LikeResult:
    enforce_csrf(request, csrf_header)
    post = require_viewable_post(db, user.id, post_id)
    existing = db.scalar(select(Like).where(Like.post_id == post.id, Like.user_id == user.id))
    if existing is not None:
        try:
            db.delete(existing)
            db.commit()
        except Exception:
            db.rollback()
            raise HTTPException(status_code=500, detail="Could not unlike the post.") from None
    response.headers["Cache-Control"] = "private, no-store"
    return like_result(db, post.id, user.id)


def comment_view(comment: Comment, viewer_id: int) -> CommentView:
    return CommentView(
        id=comment.id,
        post_id=comment.post_id,
        author=PostAuthor(
            id=comment.author.id,
            username=comment.author.username,
            display_name=comment.author.display_name,
        ),
        body=comment.body,
        created_at=comment.created_at,
        updated_at=comment.updated_at,
        can_edit=comment.author_id == viewer_id,
        can_delete=comment.author_id == viewer_id or comment.post.author_id == viewer_id,
    )


def get_accessible_comment(db: Session, user_id: int, comment_id: int) -> Comment:
    comment = db.scalar(
        select(Comment)
        .join(Post, Comment.post_id == Post.id)
        .where(
            Comment.id == comment_id,
        )
    )
    if comment is None:
        raise HTTPException(status_code=404, detail="Comment not found.")
    if not can_view_post(db, user_id, comment.post):
        raise HTTPException(status_code=404, detail="Comment not found.")
    return comment


@router.get("/{post_id}/comments", response_model=CommentPage)
def get_comments(
    post_id: int,
    response: Response,
    db: DbSession,
    limit: PageLimit = 20,
    offset: PageOffset = 0,
    user: User = Depends(get_current_user),
) -> CommentPage:
    post = require_viewable_post(db, user.id, post_id)
    visible_users = blocked_user_ids(db, user.id)
    condition = Comment.post_id == post.id, Comment.author_id.not_in(visible_users)
    total = db.scalar(select(func.count(Comment.id)).where(*condition)) or 0
    comments = list(
        db.scalars(
            select(Comment)
            .where(*condition)
            .order_by(Comment.created_at.asc(), Comment.id.asc())
            .offset(offset)
            .limit(limit)
        ).all()
    )
    response.headers["Cache-Control"] = "private, no-store"
    return CommentPage(
        items=[comment_view(comment, user.id) for comment in comments],
        total=total,
        limit=limit,
        offset=offset,
        has_more=offset + len(comments) < total,
    )


@router.post("/{post_id}/comments", response_model=CommentView, status_code=status.HTTP_201_CREATED)
def create_comment(
    post_id: int,
    payload: CommentInput,
    request: Request,
    response: Response,
    db: DbSession,
    csrf_header: CsrfHeader = None,
    user: User = Depends(get_current_user),
) -> CommentView:
    enforce_csrf(request, csrf_header)
    post = require_viewable_post(db, user.id, post_id)
    if post.author_id != user.id and post.author.comment_permission == "no_one":
        raise HTTPException(status_code=403, detail="Comments are disabled for this post.")
    comment = Comment(post_id=post.id, author_id=user.id, body=payload.body)
    try:
        db.add(comment)
        db.flush()
        add_notification(db, recipient_id=post.author_id, actor_id=user.id, kind="comment", event_key=f"comment:{comment.id}", post_id=post.id, comment_id=comment.id)
        db.commit()
        db.refresh(comment)
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Could not create the comment.") from None
    response.headers["Cache-Control"] = "private, no-store"
    return comment_view(comment, user.id)


@router.patch("/comments/{comment_id}", response_model=CommentView)
def edit_comment(
    comment_id: int,
    payload: CommentInput,
    request: Request,
    response: Response,
    db: DbSession,
    csrf_header: CsrfHeader = None,
    user: User = Depends(get_current_user),
) -> CommentView:
    enforce_csrf(request, csrf_header)
    comment = get_accessible_comment(db, user.id, comment_id)
    if comment.author_id != user.id:
        raise HTTPException(status_code=404, detail="Comment not found.")
    comment.body = payload.body
    try:
        db.commit()
        db.refresh(comment)
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Could not update the comment.") from None
    response.headers["Cache-Control"] = "private, no-store"
    return comment_view(comment, user.id)


@router.delete("/comments/{comment_id}", response_model=CommentDeleted)
def delete_comment(
    comment_id: int,
    request: Request,
    response: Response,
    db: DbSession,
    csrf_header: CsrfHeader = None,
    user: User = Depends(get_current_user),
) -> CommentDeleted:
    enforce_csrf(request, csrf_header)
    comment = get_accessible_comment(db, user.id, comment_id)
    if comment.author_id != user.id and comment.post.author_id != user.id:
        raise HTTPException(status_code=404, detail="Comment not found.")
    try:
        db.delete(comment)
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Could not delete the comment.") from None
    response.headers["Cache-Control"] = "private, no-store"
    return CommentDeleted(deleted=True)
