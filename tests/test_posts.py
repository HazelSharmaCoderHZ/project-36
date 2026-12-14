from io import BytesIO
import re

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from backend.main import app
from backend.models import Comment, Like, Post, User
from backend.profiles.storage import MAX_IMAGE_BYTES
from tests.conftest import csrf_headers

ORIGIN = "http://127.0.0.1:5173"


def png_bytes(image_format="PNG", *, size=(16, 12)):
    output = BytesIO()
    Image.new("RGB", size, (99, 92, 220)).save(output, format=image_format)
    return output.getvalue()


def register(client, username="post_user"):
    return client.post(
        "/api/auth/register",
        json={"username": username, "email": f"{username}@example.test", "password": "correct horse battery"},
        headers=csrf_headers(client),
    )


def create_post(client, caption="A quiet afternoon", image=None, filename="post.png", content_type="image/png", headers=None):
    request_headers = {"Origin": ORIGIN}
    if headers:
        request_headers.update(headers)
    return client.post(
        "/api/posts",
        data={"caption": caption},
        files={"file": (filename, image if image is not None else png_bytes(), content_type)},
        headers=request_headers,
    )


@pytest.fixture
def post_client(auth_client, tmp_path, monkeypatch):
    from backend.profiles import storage

    base = tmp_path / "private-uploads"

    def isolated_root(category="profile"):
        return base / ("posts" if category == "post" else "profile")

    monkeypatch.setattr(storage, "upload_root", isolated_root)
    return auth_client


def test_create_persist_and_retrieve_post_and_private_image(post_client, database):
    assert register(post_client).status_code == 201
    created = create_post(post_client, "  A quiet afternoon  ", headers=csrf_headers(post_client))
    assert created.status_code == 201
    post = created.json()
    assert post["caption"] == "A quiet afternoon"
    assert post["author"] == {"id": 1, "username": "post_user", "display_name": "post_user"}
    assert post["like_count"] == 0 and post["comment_count"] == 0
    assert not ({"email", "password_hash", "token", "image_path"} & post.keys())
    assert re.fullmatch(r"/api/posts/\d+/image", post["image_url"])

    _, Session = database
    with Session() as db:
        row = db.scalar(select(Post).where(Post.id == post["id"]))
        stored_filename = row.image_path
        assert re.fullmatch(r"[a-f0-9]{48}\.png", stored_filename)
    image_path = post_client.get(post["image_url"])
    assert image_path.status_code == 200
    assert image_path.headers["cache-control"] == "private, no-store"
    assert image_path.headers["x-content-type-options"] == "nosniff"
    assert Image.open(BytesIO(image_path.content)).size == (16, 12)

    engine, _ = database
    engine.dispose()
    detail = post_client.get(f"/api/posts/{post['id']}")
    assert detail.status_code == 200
    assert detail.json()["caption"] == "A quiet afternoon"
    own_posts = post_client.get("/api/posts/me")
    feed = post_client.get("/api/posts/feed")
    assert own_posts.json()["items"][0]["id"] == post["id"]
    assert feed.json()["items"][0]["id"] == post["id"]
    assert post_client.get("/api/profile/me").json()["post_count"] == 1


def test_post_feed_pagination_is_stable_and_bounded(post_client):
    assert register(post_client).status_code == 201
    ids = []
    for number in range(3):
        response = create_post(post_client, f"Image {number}", headers=csrf_headers(post_client))
        assert response.status_code == 201
        ids.append(response.json()["id"])
    first = post_client.get("/api/posts/feed?limit=2&offset=0").json()
    second = post_client.get("/api/posts/feed?limit=2&offset=2").json()
    assert first["total"] == 3 and first["has_more"] is True
    assert second["total"] == 3 and second["has_more"] is False
    assert [item["id"] for item in first["items"]] == list(reversed(ids))[0:2]
    assert [item["id"] for item in second["items"]] == [ids[0]]
    assert post_client.get("/api/posts/feed?limit=0").status_code == 422
    assert post_client.get("/api/posts/me?limit=51").status_code == 422
    assert post_client.get("/api/posts/me?offset=-1").status_code == 422


def test_caption_validation_and_editing(post_client):
    assert register(post_client).status_code == 201
    post = create_post(post_client, "Initial caption", headers=csrf_headers(post_client)).json()
    updated = post_client.patch(
        f"/api/posts/{post['id']}",
        json={"caption": "  Updated caption\nSecond line  "},
        headers=csrf_headers(post_client),
    )
    assert updated.status_code == 200
    assert updated.json()["caption"] == "Updated caption\nSecond line"
    assert post_client.get(f"/api/posts/{post['id']}").json()["caption"] == updated.json()["caption"]
    assert post_client.patch(
        f"/api/posts/{post['id']}",
        json={"caption": "x" * 2201},
        headers=csrf_headers(post_client),
    ).status_code == 422
    assert post_client.patch(
        f"/api/posts/{post['id']}",
        json={"caption": "bad\u0000caption"},
        headers=csrf_headers(post_client),
    ).status_code == 422
    assert post_client.patch(
        f"/api/posts/{post['id']}",
        json={"caption": "ok", "author_id": 22},
        headers=csrf_headers(post_client),
    ).status_code == 422


def test_unauthorized_post_and_image_access_is_rejected(auth_client):
    assert auth_client.get("/api/posts/feed").status_code == 401
    assert auth_client.get("/api/posts/me").status_code == 401
    assert auth_client.get("/api/posts/1").status_code == 401
    assert auth_client.get("/api/posts/1/image").status_code == 401
    csrf = csrf_headers(auth_client)
    assert create_post(auth_client, headers=csrf).status_code == 401
    assert auth_client.patch("/api/posts/1", json={"caption": "x"}, headers=csrf).status_code == 401
    assert auth_client.delete("/api/posts/1", headers=csrf).status_code == 401


def test_cross_account_post_and_image_access_is_hidden(post_client):
    assert register(post_client, "first_author").status_code == 201
    post = create_post(post_client, headers=csrf_headers(post_client)).json()

    other = TestClient(app)
    other.headers.update({"Origin": ORIGIN})
    assert register(other, "second_author").status_code == 201
    path = f"/api/posts/{post['id']}"
    assert other.get(path).status_code == 404
    assert other.get(path + "/image").status_code == 404
    assert other.patch(path, json={"caption": "attempt"}, headers=csrf_headers(other)).status_code == 404
    assert other.delete(path, headers=csrf_headers(other)).status_code == 404
    assert other.get("/api/posts/feed").json()["total"] == 0
    assert other.get("/api/posts/me").json()["total"] == 0


def test_traversal_path_is_never_opened_as_a_post_image(post_client, database):
    assert register(post_client).status_code == 201
    post = create_post(post_client, headers=csrf_headers(post_client)).json()
    _, Session = database
    with Session() as db:
        row = db.get(Post, post["id"])
        row.image_path = "../../backend/.env"
        db.commit()
    assert post_client.get(post["image_url"]).status_code == 404


@pytest.mark.parametrize("image_format,filename,content_type", [
    ("JPEG", "actual.jpg", "image/jpeg"),
    ("PNG", "actual.png", "image/png"),
    ("WEBP", "actual.webp", "image/webp"),
])
def test_supported_image_formats_are_accepted(post_client, image_format, filename, content_type):
    assert register(post_client).status_code == 201
    response = create_post(
        post_client,
        image=png_bytes(image_format),
        filename=filename,
        content_type=content_type,
        headers=csrf_headers(post_client),
    )
    assert response.status_code == 201
    assert post_client.get(response.json()["image_url"]).headers["content-type"] == content_type


@pytest.mark.parametrize("image,filename,content_type", [
    (b"<svg xmlns='http://www.w3.org/2000/svg'></svg>", "vector.svg", "image/svg+xml"),
    (b"not an image", "image.png", "image/png"),
    ("OVERSIZED", "big.png", "image/png"),
    ("DIMENSION", "wide.png", "image/png"),
])
def test_invalid_svg_malformed_oversized_and_dimension_images_are_rejected(
    post_client, image, filename, content_type
):
    assert register(post_client).status_code == 201
    if image == "OVERSIZED":
        image = b"x" * (MAX_IMAGE_BYTES + 1)
    elif image == "DIMENSION":
        image = png_bytes(size=(6001, 1))
    response = create_post(post_client, image=image, filename=filename, content_type=content_type, headers=csrf_headers(post_client))
    assert response.status_code == 400
    assert post_client.get("/api/posts/feed").json()["total"] == 0


def test_post_delete_removes_private_image_and_updates_profile_count(post_client, database):
    assert register(post_client).status_code == 201
    post = create_post(post_client, headers=csrf_headers(post_client)).json()
    _, Session = database
    with Session() as db:
        row = db.get(Post, post["id"])
        stored_filename = row.image_path
    from backend.profiles.storage import upload_root

    stored_path = upload_root("post") / stored_filename
    assert stored_path.is_file()
    response = post_client.delete(f"/api/posts/{post['id']}", headers=csrf_headers(post_client))
    assert response.status_code == 200 and response.json() == {"deleted": True}
    assert not stored_path.exists()
    assert post_client.get(f"/api/posts/{post['id']}").status_code == 404
    assert post_client.get(f"/api/posts/{post['id']}/image").status_code == 404
    assert post_client.get("/api/profile/me").json()["post_count"] == 0


def test_failed_post_database_operation_removes_new_image(post_client, monkeypatch, tmp_path):
    assert register(post_client).status_code == 201
    def fail_commit(_session):
        raise RuntimeError("simulated database failure")

    monkeypatch.setattr(OrmSession, "commit", fail_commit)
    response = create_post(post_client, headers=csrf_headers(post_client))
    assert response.status_code == 500
    from backend.profiles.storage import upload_root

    assert list(upload_root("post").glob("*")) == []


def test_failed_post_deletion_keeps_image_and_database_row(post_client, database, monkeypatch):
    assert register(post_client).status_code == 201
    post = create_post(post_client, headers=csrf_headers(post_client)).json()
    _, Session = database
    from backend.profiles.storage import upload_root

    with Session() as db:
        stored_filename = db.get(Post, post["id"]).image_path
    stored_path = upload_root("post") / stored_filename
    assert stored_path.is_file()

    def fail_commit(_session):
        raise RuntimeError("simulated database failure")

    monkeypatch.setattr(OrmSession, "commit", fail_commit)
    response = post_client.delete(f"/api/posts/{post['id']}", headers=csrf_headers(post_client))
    assert response.status_code == 500
    assert stored_path.is_file()
    with Session() as db:
        assert db.get(Post, post["id"]) is not None


def test_post_create_edit_delete_require_csrf(post_client):
    assert register(post_client).status_code == 201
    assert create_post(post_client, headers={}).status_code == 403
    post = create_post(post_client, headers=csrf_headers(post_client)).json()
    path = f"/api/posts/{post['id']}"
    assert post_client.patch(path, json={"caption": "updated"}).status_code == 403
    assert post_client.delete(path).status_code == 403
    assert post_client.get(path).status_code == 200


def test_engagement_counts_are_database_derived(post_client, database):
    assert register(post_client).status_code == 201
    post = create_post(post_client, headers=csrf_headers(post_client)).json()
    _, Session = database
    with Session() as db:
        owner = db.scalar(select(User).where(User.username == "post_user"))
        db.add(Like(user_id=owner.id, post_id=post["id"]))
        db.add(Comment(post_id=post["id"], author_id=owner.id, body="Test comment"))
        db.commit()
    actual = post_client.get(f"/api/posts/{post['id']}").json()
    assert actual["like_count"] == 1
    assert actual["comment_count"] == 1

