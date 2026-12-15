import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from backend.main import app
from backend.models import Comment, Like, Post, User
from tests.conftest import csrf_headers

ORIGIN = "http://127.0.0.1:5173"


def register(client, username="engage_user"):
    return client.post(
        "/api/auth/register",
        json={"username": username, "email": f"{username}@example.test", "password": "correct horse battery"},
        headers=csrf_headers(client),
    )


def create_owned_post(client, database, username="engage_user"):
    _, Session = database
    with Session() as db:
        author = db.scalar(select(User).where(User.username == username))
        post = Post(author_id=author.id, image_path="test-image.png", caption="Engagement test")
        db.add(post)
        db.commit()
        db.refresh(post)
        return post.id


def json_comment(client, post_id, body, *, headers=None):
    return client.post(
        f"/api/posts/{post_id}/comments",
        json={"body": body},
        headers=headers or csrf_headers(client),
    )


def test_like_and_unlike_are_idempotent_and_database_derived(auth_client, database):
    assert register(auth_client).status_code == 201
    post_id = create_owned_post(auth_client, database)
    path = f"/api/posts/{post_id}/like"

    first = auth_client.put(path, headers=csrf_headers(auth_client))
    second = auth_client.put(path, headers=csrf_headers(auth_client))
    assert first.status_code == second.status_code == 200
    assert first.json() == second.json() == {
        "post_id": post_id,
        "like_count": 1,
        "liked_by_current_user": True,
    }
    _, Session = database
    with Session() as db:
        assert db.scalar(select(func.count(Like.id)).where(Like.post_id == post_id)) == 1

    assert auth_client.get(f"/api/posts/{post_id}").json()["liked_by_current_user"] is True
    assert auth_client.get("/api/posts/feed").json()["items"][0]["like_count"] == 1

    first_unlike = auth_client.delete(path, headers=csrf_headers(auth_client))
    second_unlike = auth_client.delete(path, headers=csrf_headers(auth_client))
    assert first_unlike.json() == second_unlike.json() == {
        "post_id": post_id,
        "like_count": 0,
        "liked_by_current_user": False,
    }
    engine, _ = database
    engine.dispose()
    detail = auth_client.get(f"/api/posts/{post_id}").json()
    assert detail["like_count"] == 0
    assert detail["liked_by_current_user"] is False


def test_comments_create_retrieve_edit_delete_and_persist(auth_client, database):
    assert register(auth_client).status_code == 201
    post_id = create_owned_post(auth_client, database)

    created = json_comment(auth_client, post_id, "  A plain <script>text</script> comment  ")
    assert created.status_code == 201
    comment = created.json()
    assert comment["body"] == "A plain <script>text</script> comment"
    assert comment["post_id"] == post_id
    assert comment["author"] == {"id": 1, "username": "engage_user", "display_name": "engage_user"}
    assert comment["can_edit"] is True
    assert comment["id"] > 0 and comment["created_at"] and comment["updated_at"]
    assert not ({"email", "password_hash", "token"} & comment.keys())
    assert auth_client.get(f"/api/posts/{post_id}").json()["comment_count"] == 1

    engine, _ = database
    engine.dispose()
    listing = auth_client.get(f"/api/posts/{post_id}/comments")
    assert listing.status_code == 200
    assert listing.json()["items"][0]["id"] == comment["id"]
    assert listing.json()["items"][0]["body"] == comment["body"]

    edited = auth_client.patch(
        f"/api/posts/comments/{comment['id']}",
        json={"body": "Edited comment"},
        headers=csrf_headers(auth_client),
    )
    assert edited.status_code == 200
    assert edited.json()["body"] == "Edited comment"
    assert edited.json()["updated_at"]

    deleted = auth_client.delete(f"/api/posts/comments/{comment['id']}", headers=csrf_headers(auth_client))
    assert deleted.status_code == 200 and deleted.json() == {"deleted": True}
    assert auth_client.get(f"/api/posts/{post_id}/comments").json()["total"] == 0
    assert auth_client.get(f"/api/posts/{post_id}").json()["comment_count"] == 0


def test_comments_are_paginated_in_stable_order(auth_client, database):
    assert register(auth_client).status_code == 201
    post_id = create_owned_post(auth_client, database)
    ids = []
    for body in ("first", "second", "third"):
        response = json_comment(auth_client, post_id, body)
        assert response.status_code == 201
        ids.append(response.json()["id"])

    first = auth_client.get(f"/api/posts/{post_id}/comments?limit=2&offset=0").json()
    second = auth_client.get(f"/api/posts/{post_id}/comments?limit=2&offset=2").json()
    assert first["total"] == 3 and first["has_more"] is True
    assert second["total"] == 3 and second["has_more"] is False
    assert [item["id"] for item in first["items"]] == ids[:2]
    assert [item["id"] for item in second["items"]] == ids[2:]
    assert auth_client.get(f"/api/posts/{post_id}/comments?limit=0").status_code == 422


@pytest.mark.parametrize("body", ["", "   ", "x" * 1001, "bad\u0000text"])
def test_invalid_comments_are_rejected(auth_client, database, body):
    assert register(auth_client).status_code == 201
    post_id = create_owned_post(auth_client, database)
    response = json_comment(auth_client, post_id, body)
    assert response.status_code == 422
    assert auth_client.get(f"/api/posts/{post_id}/comments").json()["total"] == 0


def test_like_comment_and_post_access_require_authentication(auth_client):
    assert auth_client.get("/api/posts/1/like").status_code == 405
    assert auth_client.get("/api/posts/1/comments").status_code == 401
    csrf = csrf_headers(auth_client)
    assert auth_client.put("/api/posts/1/like", headers=csrf).status_code == 401
    assert json_comment(auth_client, 1, "Unauthorized", headers=csrf).status_code == 401
    assert auth_client.patch("/api/posts/comments/1", json={"body": "x"}, headers=csrf).status_code == 401
    assert auth_client.delete("/api/posts/comments/1", headers=csrf).status_code == 401


def test_cross_account_cannot_like_or_read_or_write_comments_on_private_posts(auth_client, database):
    assert register(auth_client, "post_owner").status_code == 201
    post_id = create_owned_post(auth_client, database, "post_owner")
    other = TestClient(app)
    other.headers.update({"Origin": ORIGIN})
    assert register(other, "other_account").status_code == 201

    assert other.put(f"/api/posts/{post_id}/like", headers=csrf_headers(other)).status_code == 404
    assert other.delete(f"/api/posts/{post_id}/like", headers=csrf_headers(other)).status_code == 404
    assert other.get(f"/api/posts/{post_id}/comments").status_code == 404
    assert json_comment(other, post_id, "Cannot access", headers=csrf_headers(other)).status_code == 404
    assert other.get("/api/posts/feed").json()["total"] == 0


def test_comment_author_cannot_edit_comments_and_post_owner_can_delete_them(auth_client, database):
    assert register(auth_client, "post_owner").status_code == 201
    post_id = create_owned_post(auth_client, database, "post_owner")
    other = TestClient(app)
    other.headers.update({"Origin": ORIGIN})
    assert register(other, "comment_author").status_code == 201
    _, Session = database
    with Session() as db:
        author = db.scalar(select(User).where(User.username == "comment_author"))
        comment = Comment(post_id=post_id, author_id=author.id, body="private comment")
        db.add(comment)
        db.commit()
        db.refresh(comment)
        comment_id = comment.id

    # The post owner can see the comment, but does not own it.
    visible = auth_client.get(f"/api/posts/{post_id}/comments").json()["items"][0]
    assert visible["can_edit"] is False
    assert auth_client.patch(
        f"/api/posts/comments/{comment_id}", json={"body": "stolen"}, headers=csrf_headers(auth_client)
    ).status_code == 404
    assert auth_client.delete(f"/api/posts/comments/{comment_id}", headers=csrf_headers(auth_client)).status_code == 200
    # Its author cannot read the comments because the containing post is private.
    assert other.get(f"/api/posts/{post_id}/comments").status_code == 404


def test_engagement_mutations_require_csrf(auth_client, database):
    assert register(auth_client).status_code == 201
    post_id = create_owned_post(auth_client, database)
    assert auth_client.put(f"/api/posts/{post_id}/like").status_code == 403
    assert json_comment(auth_client, post_id, "no csrf", headers={"Origin": ORIGIN}).status_code == 403
    assert auth_client.patch("/api/posts/comments/1", json={"body": "x"}).status_code == 403
    assert auth_client.delete("/api/posts/comments/1").status_code == 403
    assert auth_client.get(f"/api/posts/{post_id}/comments").status_code == 200


def test_deleting_post_cascades_likes_and_comments(auth_client, database):
    assert register(auth_client).status_code == 201
    post_id = create_owned_post(auth_client, database)
    _, Session = database
    with Session() as db:
        user = db.scalar(select(User).where(User.username == "engage_user"))
        db.add(Like(user_id=user.id, post_id=post_id))
        db.add(Comment(author_id=user.id, post_id=post_id, body="will be removed"))
        db.commit()

    response = auth_client.delete(f"/api/posts/{post_id}", headers=csrf_headers(auth_client))
    assert response.status_code == 200
    with Session() as db:
        assert db.scalar(select(func.count(Like.id)).where(Like.post_id == post_id)) == 0
        assert db.scalar(select(func.count(Comment.id)).where(Comment.post_id == post_id)) == 0
