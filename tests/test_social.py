from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select

from backend.main import app
from backend.models import Follow, Post, User
from tests.conftest import csrf_headers

ORIGIN = "http://127.0.0.1:5173"


def new_client():
    client = TestClient(app)
    client.headers.update({"Origin": ORIGIN})
    return client


def register(client, username):
    return client.post("/api/auth/register", json={
        "username": username,
        "email": f"{username}@example.test",
        "password": "correct horse battery",
    }, headers=csrf_headers(client))


def make_post(client, caption="synthetic post"):
    data = BytesIO()
    Image.new("RGB", (12, 12), (77, 91, 211)).save(data, format="PNG")
    return client.post("/api/posts", data={"caption": caption}, files={"file": ("post.png", data.getvalue(), "image/png")}, headers=csrf_headers(client))


def pair(auth_client):
    first = register(auth_client, "first_user")
    assert first.status_code == 201
    second = new_client()
    second_result = register(second, "second_user")
    assert second_result.status_code == 201
    return auth_client, second, first.json()["id"], second_result.json()["id"]


def accept(first, second, first_id):
    response = first.put(f"/api/social/follows/{second.get('/api/auth/me').json()['id']}", headers=csrf_headers(first))
    assert response.status_code == 200 and response.json()["state"] == "pending"
    result = second.post(f"/api/social/follows/{first_id}/accept", headers=csrf_headers(second))
    assert result.status_code == 200 and result.json()["state"] == "accepted"


def test_follow_request_lifecycle_and_counts(auth_client, database):
    first, second, first_id, second_id = pair(auth_client)
    attacker = new_client()
    attacker_result = register(attacker, "unauthorized_user")
    assert attacker_result.status_code == 201
    path = f"/api/social/follows/{second_id}"
    request = first.put(path, headers=csrf_headers(first))
    assert request.status_code == 200 and request.json()["state"] == "pending"
    assert first.put(path, headers=csrf_headers(first)).json()["state"] == "pending"
    assert first.get("/api/profile/me").json()["following_count"] == 0
    assert second.get("/api/social/requests").json()["total"] == 1
    assert attacker.post(f"/api/social/follows/{first_id}/accept", headers=csrf_headers(attacker)).status_code == 404
    assert first.post(f"/api/social/follows/{first_id}/accept", headers=csrf_headers(first)).status_code == 404
    accepted = second.post(f"/api/social/follows/{first_id}/accept", headers=csrf_headers(second))
    assert accepted.status_code == 200 and accepted.json()["state"] == "accepted"
    assert first.get("/api/profile/me").json()["following_count"] == 1
    assert second.get("/api/profile/me").json()["follower_count"] == 1
    assert second.post(f"/api/social/follows/{first_id}/accept", headers=csrf_headers(second)).status_code == 404
    assert first.delete(path, headers=csrf_headers(first)).json()["state"] == "none"
    assert first.get("/api/profile/me").json()["following_count"] == 0


def test_cancel_decline_self_follow_and_csrf(auth_client):
    first, second, first_id, second_id = pair(auth_client)
    path = f"/api/social/follows/{second_id}"
    assert first.put(f"/api/social/follows/{first_id}", headers=csrf_headers(first)).status_code == 404
    assert first.put(path).status_code == 403
    assert first.put(path, headers=csrf_headers(first)).json()["state"] == "pending"
    assert second.post(f"/api/social/follows/{first_id}/decline", headers=csrf_headers(second)).status_code == 200
    assert second.get("/api/social/requests").json()["total"] == 0
    assert first.delete(path, headers=csrf_headers(first)).json()["state"] == "none"


def test_accepted_follow_enables_posts_comments_likes_and_authorized_profile(auth_client):
    first, second, first_id, second_id = pair(auth_client)
    post = make_post(second).json()
    data = BytesIO()
    Image.new("RGB", (9, 9), (55, 88, 133)).save(data, format="PNG")
    upload = second.put("/api/profile/picture", files={"file": ("avatar.png", data.getvalue(), "image/png")}, headers=csrf_headers(second))
    assert upload.status_code == 200
    assert first.get(f"/api/profile/users/{second_id}/picture").status_code == 404
    assert first.get("/api/posts/feed").json()["total"] == 0
    assert first.get(f"/api/posts/{post['id']}").status_code == 404
    assert first.get(f"/api/profile/users/{second_id}").status_code == 404
    assert first.get(f"/api/posts/users/{second_id}").status_code == 404
    assert first.put(f"/api/posts/{post['id']}/like", headers=csrf_headers(first)).status_code == 404
    assert first.post(f"/api/posts/{post['id']}/comments", json={"body": "Hi"}, headers=csrf_headers(first)).status_code == 404
    accept(first, second, first_id)
    feed = first.get("/api/posts/feed").json()
    assert feed["total"] == 1 and feed["items"][0]["id"] == post["id"]
    assert first.get(f"/api/posts/{post['id']}/image").status_code == 200
    assert first.get(f"/api/profile/users/{second_id}").status_code == 200
    assert first.get(f"/api/profile/users/{second_id}/picture").status_code == 200
    assert first.get(f"/api/social/users/{first_id}/following").json()["items"][0]["id"] == second_id
    assert second.get(f"/api/social/users/{second_id}/followers").json()["items"][0]["id"] == first_id
    assert first.put(f"/api/posts/{post['id']}/like", headers=csrf_headers(first)).json()["like_count"] == 1
    comment = first.post(f"/api/posts/{post['id']}/comments", json={"body": "A thoughtful reply"}, headers=csrf_headers(first))
    assert comment.status_code == 201
    assert second.get(f"/api/posts/{post['id']}/comments").json()["items"][0]["body"] == "A thoughtful reply"
    assert second.patch(f"/api/posts/{post['id']}", json={"caption": "stolen"}, headers=csrf_headers(second)).status_code == 200
    assert first.patch(f"/api/posts/{post['id']}", json={"caption": "stolen"}, headers=csrf_headers(first)).status_code == 404
    assert first.delete(f"/api/posts/{post['id']}", headers=csrf_headers(first)).status_code == 404


def test_authorized_comment_owner_edit_and_post_owner_delete(auth_client):
    first, second, first_id, second_id = pair(auth_client)
    post = make_post(second).json()
    accept(first, second, first_id)
    comment = first.post(f"/api/posts/{post['id']}/comments", json={"body": "First"}, headers=csrf_headers(first)).json()
    comment_path = f"/api/posts/comments/{comment['id']}"
    assert second.patch(comment_path, json={"body": "owner cannot edit"}, headers=csrf_headers(second)).status_code == 404
    assert first.patch(comment_path, json={"body": "Edited"}, headers=csrf_headers(first)).status_code == 200
    assert second.delete(comment_path, headers=csrf_headers(second)).status_code == 200


def test_unfollow_and_remove_follower_revoke_access(auth_client):
    first, second, first_id, second_id = pair(auth_client)
    post = make_post(second).json()
    accept(first, second, first_id)
    assert first.get(f"/api/posts/{post['id']}").status_code == 200
    assert second.delete(f"/api/social/followers/{first_id}", headers=csrf_headers(second)).status_code == 200
    assert first.get(f"/api/posts/{post['id']}").status_code == 404
    assert first.get(f"/api/posts/{post['id']}/image").status_code == 404
    assert first.get(f"/api/profile/users/{second_id}").status_code == 404


def test_follower_can_unfollow_and_revokes_access(auth_client):
    first, second, first_id, second_id = pair(auth_client)
    post = make_post(second).json()
    accept(first, second, first_id)
    assert first.delete(f"/api/social/follows/{second_id}", headers=csrf_headers(first)).status_code == 200
    assert first.get(f"/api/posts/{post['id']}").status_code == 404


def test_block_revokes_relationship_and_all_access(auth_client):
    first, second, first_id, second_id = pair(auth_client)
    post = make_post(second).json()
    first_post = make_post(first, "first account post").json()
    accept(first, second, first_id)
    assert second.put(f"/api/social/follows/{first_id}", headers=csrf_headers(second)).status_code == 200
    assert first.post(f"/api/social/follows/{second_id}/accept", headers=csrf_headers(first)).status_code == 200
    assert first.get(f"/api/posts/{post['id']}").status_code == 200
    assert second.get(f"/api/posts/{first_post['id']}").status_code == 200
    assert first.put(f"/api/social/users/{second_id}/block", headers=csrf_headers(first)).json() == {"blocked": True}
    blocked_list = first.get("/api/social/blocks").json()
    assert blocked_list["total"] == 1 and blocked_list["items"][0]["id"] == second_id
    assert first.get(f"/api/posts/{post['id']}").status_code == 404
    assert first.get(f"/api/posts/{post['id']}/image").status_code == 404
    assert second.get(f"/api/profile/users/{first_id}").status_code == 404
    assert second.get(f"/api/posts/{first_post['id']}").status_code == 404
    assert first.get("/api/profile/me").json()["following_count"] == 0
    assert second.get("/api/profile/me").json()["follower_count"] == 0
    assert first.delete(f"/api/social/users/{second_id}/block", headers=csrf_headers(first)).json() == {"blocked": False}
    assert first.get(f"/api/posts/{post['id']}").status_code == 404


def test_relationship_lists_and_local_search_are_restricted_and_paginated(auth_client, database, monkeypatch):
    first, second, first_id, second_id = pair(auth_client)
    _, Session = database
    with Session() as db:
        test_user = db.get(User, second_id)
        test_user.is_test_account = True
        test_user.bio = "private synthetic biography"
        third = User(username="third_user", email="third@example.test", password_hash="not-a-login-hash", display_name="Third User", is_test_account=True)
        db.add(third)
        db.commit()
    monkeypatch.setenv("VIBLY_ENABLE_LOCAL_TEST_SEARCH", "true")
    result = first.get("/api/social/search?q=user&limit=1&offset=0")
    assert result.status_code == 200 and result.json()["total"] == 2
    assert result.json()["items"] == [{"id": second_id, "username": "second_user", "display_name": "second_user", "relationship_status": "none"}]
    assert "bio" not in result.text and "email" not in result.text
    second_page = first.get("/api/social/search?q=user&limit=1&offset=1")
    assert second_page.json()["items"][0]["username"] == "third_user"
    assert second_page.json()["offset"] == 1
    assert first.get("/api/social/search?q=s&limit=1").status_code == 422
    monkeypatch.setenv("APP_ENV", "production")
    assert first.get("/api/social/search?q=second").status_code == 404


def test_search_disabled_by_default_and_follow_requires_csrf(auth_client, monkeypatch):
    first, second, first_id, second_id = pair(auth_client)
    monkeypatch.delenv("VIBLY_ENABLE_LOCAL_TEST_SEARCH", raising=False)
    assert first.get("/api/social/search?q=second").status_code == 404
    assert first.put(f"/api/social/follows/{second_id}").status_code == 403


def test_blocked_authors_are_removed_from_comment_and_aggregate_responses(auth_client):
    owner = auth_client
    assert register(owner, "content_owner").status_code == 201
    owner_id = owner.get("/api/auth/me").json()["id"]
    post = make_post(owner).json()
    author = new_client()
    author_result = register(author, "commenter").json()
    viewer = new_client()
    viewer_result = register(viewer, "blocked_viewer").json()
    author_id = author_result["id"]
    viewer_id = viewer_result["id"]

    for follower, follower_id in ((author, author_id), (viewer, viewer_id)):
        assert follower.put(f"/api/social/follows/{owner_id}", headers=csrf_headers(follower)).status_code == 200
        assert owner.post(f"/api/social/follows/{follower_id}/accept", headers=csrf_headers(owner)).status_code == 200

    assert author.put(f"/api/posts/{post['id']}/like", headers=csrf_headers(author)).json()["like_count"] == 1
    comment = author.post(f"/api/posts/{post['id']}/comments", json={"body": "private after block"}, headers=csrf_headers(author))
    assert comment.status_code == 201
    before = viewer.get(f"/api/posts/{post['id']}").json()
    assert before["like_count"] == 1 and before["comment_count"] == 1
    assert viewer.get(f"/api/posts/{post['id']}/comments").json()["total"] == 1

    assert viewer.put(f"/api/social/users/{author_id}/block", headers=csrf_headers(viewer)).status_code == 200
    hidden = viewer.get(f"/api/posts/{post['id']}").json()
    assert hidden["like_count"] == 0 and hidden["comment_count"] == 0
    comments = viewer.get(f"/api/posts/{post['id']}/comments").json()
    assert comments["total"] == 0 and comments["items"] == []
    # Blocking is scoped to the two accounts and does not hide this comment
    # from the post owner, who has not blocked its author.
    assert owner.get(f"/api/posts/{post['id']}/comments").json()["total"] == 1
