from sqlalchemy.orm import Session

from backend.models import Notification


def add_notification(
    db: Session,
    *,
    recipient_id: int,
    actor_id: int,
    kind: str,
    event_key: str,
    post_id: int | None = None,
    comment_id: int | None = None,
    like_id: int | None = None,
    follow_id: int | None = None,
) -> None:
    if recipient_id == actor_id:
        return
    db.add(Notification(
        recipient_id=recipient_id,
        actor_id=actor_id,
        type=kind,
        event_key=event_key,
        post_id=post_id,
        comment_id=comment_id,
        like_id=like_id,
        follow_id=follow_id,
    ))
