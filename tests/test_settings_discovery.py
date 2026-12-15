from io import BytesIO

from PIL import Image

from tests.conftest import csrf_headers
from tests.test_social import new_client, register


def upload_post(client, caption="Private test post"):
    data = BytesIO()
    Image.new("RGB", (12, 12), (99, 82, 210)).save(data, format="PNG")
    response = client.post("/api/posts", data={"caption": caption}, files={"file": ("post.png", data.getvalue(), "image/png")}, headers=csrf_headers(client))
    assert response.status_code == 201
    return response.json()


def test_new_accounts_search_by_default_and_private_follow_interaction(auth_client, monkeypatch):
    monkeypatch.setenv("VIBLY_ENABLE_LOCAL_TEST_SEARCH", "true")
    first = auth_client
    assert register(first, "new_first").status_code == 201
    second = new_client()
    assert register(second, "new_second").status_code == 201
    first_id, second_id = first.get("/api/auth/me").json()["id"], second.get("/api/auth/me").json()["id"]

    assert first.get("/api/settings/privacy").json() == {"is_private": True, "can_make_public": True, "comment_permission": "followers"}
    assert first.get("/api/social/search?q=new_second").json()["total"] == 1
    assert second.get("/api/social/search?q=new_first").json()["total"] == 1
    result = first.get("/api/social/search?q=new_second").json()
    assert [row["id"] for row in result["items"]] == [second_id]
    assert "email" not in str(result) and "bio" not in str(result)

    post = upload_post(second)
    preview = first.get(f"/api/profile/users/{second_id}")
    assert preview.status_code == 200 and preview.json()["is_private"] is True
    assert first.get(f"/api/posts/{post['id']}/image").status_code == 404
    pending = first.put(f"/api/social/follows/{second_id}", headers=csrf_headers(first))
    assert pending.json()["state"] == "pending"
    assert first.get(f"/api/profile/users/{second_id}").status_code == 200
    assert second.get("/api/social/requests").json()["items"][0]["user"]["id"] == first_id
    assert second.post(f"/api/social/follows/{first_id}/accept", headers=csrf_headers(second)).json()["state"] == "accepted"

    assert first.get(f"/api/profile/users/{second_id}").status_code == 200
    assert first.get(f"/api/posts/{post['id']}/image").status_code == 200
    assert first.get(f"/api/social/users/{second_id}/followers").json()["items"][0]["id"] == first_id
    liked = first.put(f"/api/posts/{post['id']}/like", headers=csrf_headers(first))
    assert liked.status_code == 200 and liked.json()["like_count"] == 1
    comment = first.post(f"/api/posts/{post['id']}/comments", json={"body": "Allowed after approval"}, headers=csrf_headers(first))
    assert comment.status_code == 201

    saved = second.patch("/api/settings/privacy", json={"comment_permission": "no_one"}, headers=csrf_headers(second))
    assert saved.status_code == 200 and saved.json()["comment_permission"] == "no_one"
    assert first.get(f"/api/posts/{post['id']}").json()["can_comment"] is False
    assert first.post(f"/api/posts/{post['id']}/comments", json={"body": "Should be denied"}, headers=csrf_headers(first)).status_code == 403
    assert second.patch("/api/settings/privacy", json={"comment_permission": "followers"}, headers=csrf_headers(second)).status_code == 200
    assert first.post(f"/api/posts/{post['id']}/comments", json={"body": "Allowed again"}, headers=csrf_headers(first)).status_code == 201

    assert second.delete(f"/api/social/followers/{first_id}", headers=csrf_headers(second)).status_code == 200
    assert first.get(f"/api/posts/{post['id']}").status_code == 404
    assert first.get(f"/api/posts/{post['id']}/comments").status_code == 404
    assert first.get(f"/api/social/users/{second_id}/following").status_code == 404


def test_blocked_accounts_are_filtered_and_unblockable(auth_client, monkeypatch):
    monkeypatch.setenv("VIBLY_ENABLE_LOCAL_TEST_SEARCH", "true")
    first, second = auth_client, new_client()
    assert register(first, "finder_user").status_code == 201
    assert register(second, "hidden_user").status_code == 201
    second_id = second.get("/api/auth/me").json()["id"]
    assert first.get("/api/social/search?q=hidden").json()["total"] == 1
    assert first.put(f"/api/social/users/{second_id}/block", headers=csrf_headers(first)).status_code == 200
    assert first.get("/api/social/search?q=hidden").json()["total"] == 0
    assert first.delete(f"/api/social/users/{second_id}/block", headers=csrf_headers(first)).status_code == 200
    assert first.get("/api/social/search?q=hidden").json()["total"] == 1


def test_privacy_settings_require_auth_csrf_and_valid_values(auth_client):
    client = new_client()
    assert client.get("/api/settings/privacy").status_code == 401
    assert register(client, "settings_owner").status_code == 201
    assert client.patch("/api/settings/privacy", json={"is_private": False}).status_code == 403
    invalid = client.patch("/api/settings/privacy", json={"comment_permission": "everyone"}, headers=csrf_headers(client))
    assert invalid.status_code == 422
    assert client.get("/api/settings/privacy").json()["comment_permission"] == "followers"


def test_public_account_access_and_visibility_transitions(auth_client, monkeypatch):
    monkeypatch.setenv("VIBLY_ENABLE_LOCAL_TEST_SEARCH", "true")
    first, second = auth_client, new_client()
    assert register(first, "private_viewer").status_code == 201
    assert register(second, "public_owner").status_code == 201
    viewer_id = first.get("/api/auth/me").json()["id"]
    owner_id = second.get("/api/auth/me").json()["id"]
    post = upload_post(second)

    assert first.get(f"/api/profile/users/{owner_id}").status_code == 200
    assert first.get(f"/api/posts/{post['id']}").status_code == 404
    assert second.patch("/api/settings/privacy", json={"is_private": False}, headers=csrf_headers(second)).json()["is_private"] is False
    assert first.get(f"/api/posts/{post['id']}").status_code == 200
    assert first.put(f"/api/social/follows/{owner_id}", headers=csrf_headers(first)).json()["state"] == "accepted"
    assert second.get("/api/notifications/unread-count").json()["count"] == 1
    assert second.patch("/api/settings/privacy", json={"is_private": True}, headers=csrf_headers(second)).json()["is_private"] is True
    # Existing accepted followers retain their approved access; new requests are private again.
    assert first.get(f"/api/posts/{post['id']}").status_code == 200
    assert first.delete(f"/api/social/follows/{owner_id}", headers=csrf_headers(first)).status_code == 200
    assert first.get(f"/api/posts/{post['id']}").status_code == 404
    assert first.put(f"/api/social/follows/{owner_id}", headers=csrf_headers(first)).json()["state"] == "pending"
    # Making private -> public accepts pending requests and grants access.
    assert second.patch("/api/settings/privacy", json={"is_private": False}, headers=csrf_headers(second)).status_code == 200
    assert first.get(f"/api/posts/{post['id']}").status_code == 200
