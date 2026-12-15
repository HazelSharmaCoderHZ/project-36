from io import BytesIO

from PIL import Image

from tests.conftest import csrf_headers
from tests.test_social import new_client, register


def make_image_upload(client, path, *, is_avatar=False):
    buffer = BytesIO()
    Image.new("RGB", (12, 12), (97, 85, 219)).save(buffer, format="PNG")
    if is_avatar:
        return client.put(path, files={"file": ("avatar.png", buffer.getvalue(), "image/png")}, headers=csrf_headers(client))
    return client.post(path, data={"caption": "A private caption preview"}, files={"file": ("post.png", buffer.getvalue(), "image/png")}, headers=csrf_headers(client))


def test_two_registered_accounts_private_preview_notifications_and_public_visibility(auth_client, monkeypatch):
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("VIBLY_ENABLE_LOCAL_TEST_SEARCH", "true")
    first, second = auth_client, new_client()
    assert register(first, "alpha_viewer").status_code == 201
    assert register(second, "beta_owner").status_code == 201
    first_id = first.get("/api/auth/me").json()["id"]
    second_id = second.get("/api/auth/me").json()["id"]

    # Both ordinary registrations are searchable without per-account opt-in.
    assert first.get("/api/social/search?q=ETA_OWN").json()["total"] == 1
    assert second.get("/api/social/search?q=alpha").json()["total"] == 1
    post = make_image_upload(second, "/api/posts").json()
    assert make_image_upload(second, "/api/profile/picture", is_avatar=True).status_code == 200
    assert second.put(f"/api/posts/{post['id']}/like", headers=csrf_headers(second)).status_code == 200
    assert second.get("/api/notifications/unread-count").json()["count"] == 0

    preview = first.get(f"/api/profile/users/{second_id}")
    assert preview.status_code == 200
    assert preview.json()["is_private"] is True
    assert preview.json()["username"] == "beta_owner"
    assert first.get(f"/api/profile/users/{second_id}/picture").status_code == 200
    assert first.get(f"/api/posts/{post['id']}").status_code == 404
    assert first.get(f"/api/posts/{post['id']}/image").status_code == 404
    assert first.get(f"/api/posts/users/{second_id}").status_code == 404

    pending = first.put(f"/api/social/follows/{second_id}", headers=csrf_headers(first))
    assert pending.json()["state"] == "pending"
    assert first.put(f"/api/social/follows/{second_id}", headers=csrf_headers(first)).json()["state"] == "pending"
    activity = second.get("/api/notifications").json()
    assert activity["total"] == 1 and activity["items"][0]["type"] == "follow_request"
    assert second.get("/api/notifications/unread-count").json()["count"] == 1
    notification_id = activity["items"][0]["id"]
    assert second.patch(f"/api/notifications/{notification_id}/read").status_code == 403
    assert second.patch(f"/api/notifications/{notification_id}/read", headers=csrf_headers(second)).status_code == 200
    assert second.get("/api/notifications/unread-count").json()["count"] == 0
    assert second.patch("/api/notifications/read-all").status_code == 403
    assert second.patch("/api/notifications/read-all", headers=csrf_headers(second)).status_code == 200
    assert second.get("/api/notifications/unread-count").json()["count"] == 0

    assert second.post(f"/api/social/follows/{first_id}/accept", headers=csrf_headers(second)).status_code == 200
    assert first.get(f"/api/posts/{post['id']}").status_code == 200
    assert first.get(f"/api/posts/{post['id']}/image").status_code == 200
    assert first.get(f"/api/social/users/{second_id}/followers").json()["items"][0]["id"] == first_id
    assert first.get("/api/notifications").json()["items"][0]["type"] == "follow_accepted"
    assert second.get("/api/notifications").json()["items"][0]["type"] == "new_follower"

    assert first.put(f"/api/posts/{post['id']}/like", headers=csrf_headers(first)).status_code == 200
    assert first.put(f"/api/posts/{post['id']}/like", headers=csrf_headers(first)).status_code == 200
    assert first.post(f"/api/posts/{post['id']}/comments", json={"body": "Hello from the other account"}, headers=csrf_headers(first)).status_code == 201
    owner_activity = second.get("/api/notifications").json()
    kinds = [item["type"] for item in owner_activity["items"]]
    assert kinds.count("like") == 1 and kinds.count("comment") == 1
    assert next(item for item in owner_activity["items"] if item["type"] == "comment")["comment_preview"] == "Hello from the other account"
    assert second.get("/api/notifications/unread-count").json()["count"] == 3

    # Public mode exposes content to signed-in local users and auto-accepts follows.
    assert second.patch("/api/settings/privacy", json={"is_private": False}, headers=csrf_headers(second)).json()["is_private"] is False
    third = new_client()
    assert register(third, "gamma_local").status_code == 201
    third_id = third.get("/api/auth/me").json()["id"]
    monkeypatch.setenv("APP_ENV", "production")
    assert third.get(f"/api/profile/users/{second_id}").status_code == 404
    assert third.get(f"/api/posts/{post['id']}").status_code == 404
    monkeypatch.setenv("APP_ENV", "test")
    assert third.get(f"/api/posts/{post['id']}").status_code == 200
    assert third.put(f"/api/social/follows/{second_id}", headers=csrf_headers(third)).json()["state"] == "accepted"
    assert second.get("/api/notifications/unread-count").json()["count"] == 4

    # Switching back to private preserves existing accepted followers, but new requests require approval.
    assert second.patch("/api/settings/privacy", json={"is_private": True}, headers=csrf_headers(second)).json()["is_private"] is True
    assert third.get(f"/api/posts/{post['id']}").status_code == 200
    assert third.delete(f"/api/social/follows/{second_id}", headers=csrf_headers(third)).status_code == 200
    assert third.get(f"/api/posts/{post['id']}").status_code == 404
    assert third.put(f"/api/social/follows/{second_id}", headers=csrf_headers(third)).json()["state"] == "pending"
    assert second.patch("/api/settings/privacy", json={"is_private": False}, headers=csrf_headers(second)).status_code == 200
    assert third.get(f"/api/posts/{post['id']}").status_code == 200

    # Blocking wins over public visibility, hides stale activity, and does not restore follows.
    assert second.put(f"/api/social/users/{first_id}/block", headers=csrf_headers(second)).status_code == 200
    assert first.get(f"/api/posts/{post['id']}").status_code == 404
    assert first.get(f"/api/profile/users/{second_id}").status_code == 404
    assert first.get("/api/social/search?q=beta").json()["total"] == 0
    assert second.get("/api/notifications/unread-count").json()["count"] == 1
    assert second.delete(f"/api/social/users/{first_id}/block", headers=csrf_headers(second)).status_code == 200
    assert first.get(f"/api/posts/{post['id']}").status_code == 200
