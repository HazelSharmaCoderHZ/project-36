from io import BytesIO
import re

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select

from backend.main import app
from backend.models import Follow, Post, User
from backend.profiles.storage import MAX_IMAGE_BYTES
from tests.conftest import csrf_headers


def register(client, username="profile_user"):
    return client.post(
        "/api/auth/register",
        json={"username": username, "email": f"{username}@example.test", "password": "correct horse battery"},
        headers=csrf_headers(client),
    )


def image_bytes(image_format="PNG", *, exif=None, size=(12, 9)):
    image = Image.new("RGB", size, (88, 104, 221))
    output = BytesIO()
    image.save(output, format=image_format, **({"exif": exif} if exif is not None else {}))
    return output.getvalue()


def upload(client, data, filename="photo.png", content_type="image/png", headers=None):
    request_headers = {"Origin": "http://127.0.0.1:5173"}
    if headers:
        request_headers.update(headers)
    return client.put(
        "/api/profile/picture",
        files={"file": (filename, data, content_type)},
        headers=request_headers,
    )


@pytest.fixture
def profile_client(auth_client, tmp_path, monkeypatch):
    from backend.profiles import storage

    base = tmp_path / "private-profile-files"
    monkeypatch.setattr(storage, "upload_root", lambda category="profile": base / "posts" if category == "post" else base)
    return auth_client


def test_profile_is_authenticated_private_and_contains_real_counts(profile_client, database):
    assert register(profile_client).status_code == 201
    _, Session = database
    with Session() as db:
        owner = db.scalar(select(User).where(User.username == "profile_user"))
        other = User(
            username="second_user",
            email="second@example.test",
            password_hash="not-a-real-login-hash",
            display_name="Second User",
        )
        db.add(other)
        db.flush()
        db.add(Post(author_id=owner.id, image_path="private-test.png", caption="test"))
        db.add(Follow(follower_id=other.id, followed_id=owner.id, state="accepted"))
        db.add(Follow(follower_id=owner.id, followed_id=other.id, state="accepted"))
        db.commit()

    response = profile_client.get("/api/profile/me")
    assert response.status_code == 200
    assert response.json()["username"] == "profile_user"
    assert response.json()["display_name"] == "profile_user"
    assert response.json()["post_count"] == 1
    assert response.json()["follower_count"] == 1
    assert response.json()["following_count"] == 1
    assert response.json()["has_profile_picture"] is False
    assert response.headers["cache-control"] == "private, no-store"
    assert not ({"email", "password_hash", "token", "password"} & response.json().keys())


def test_profile_update_persists_after_database_connection_restart(profile_client, database):
    assert register(profile_client).status_code == 201
    headers = csrf_headers(profile_client)
    response = profile_client.patch(
        "/api/profile/me",
        json={"display_name": "  Asha Rao  ", "bio": "  New here.\nI like quiet places.  "},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["display_name"] == "Asha Rao"
    assert response.json()["bio"] == "New here.\nI like quiet places."
    engine, Session = database
    engine.dispose()
    with Session() as db:
        user = db.scalar(select(User).where(User.username == "profile_user"))
        assert user.display_name == "Asha Rao"
        assert user.bio == "New here.\nI like quiet places."
    assert profile_client.get("/api/profile/me").json()["display_name"] == "Asha Rao"


@pytest.mark.parametrize(
    "payload",
    [
        {"display_name": "   "},
        {"display_name": "x" * 81},
        {"display_name": None},
        {"bio": "x" * 301},
        {"bio": "private\u0000text"},
        {"email": "new@example.test"},
    ],
)
def test_invalid_profile_updates_are_rejected(profile_client, payload):
    assert register(profile_client).status_code == 201
    response = profile_client.patch("/api/profile/me", json=payload, headers=csrf_headers(profile_client))
    assert response.status_code == 422


def test_profile_update_rejects_missing_fields(profile_client):
    assert register(profile_client).status_code == 201
    response = profile_client.patch("/api/profile/me", json={}, headers=csrf_headers(profile_client))
    assert response.status_code == 422


def test_profile_endpoints_require_authentication(auth_client):
    assert auth_client.get("/api/profile/me").status_code == 401
    assert auth_client.get("/api/profile/picture").status_code == 401
    csrf = csrf_headers(auth_client)
    assert auth_client.patch("/api/profile/me", json={"display_name": "Someone"}, headers=csrf).status_code == 401
    assert upload(auth_client, image_bytes(), headers=csrf).status_code == 401
    assert auth_client.delete("/api/profile/picture", headers=csrf).status_code == 401


@pytest.mark.parametrize("image_format,filename,content_type", [
    ("JPEG", "portrait.jpg", "image/jpeg"),
    ("PNG", "portrait.png", "image/png"),
    ("WEBP", "portrait.webp", "image/webp"),
])
def test_valid_profile_image_upload_is_reencoded_and_private(
    profile_client, image_format, filename, content_type, database
):
    assert register(profile_client).status_code == 201
    exif = Image.Exif()
    exif[270] = "Synthetic location metadata"
    response = upload(profile_client, image_bytes(image_format, exif=exif), filename, content_type, csrf_headers(profile_client))
    assert response.status_code == 200
    assert response.json()["has_profile_picture"] is True
    assert not ({"email", "password_hash", "token"} & response.json().keys())
    _, Session = database
    with Session() as db:
        stored_name = db.scalar(select(User).where(User.username == "profile_user")).avatar_path
    assert re.fullmatch(r"[a-f0-9]{48}\.(?:jpg|png|webp)", stored_name)
    assert "/" not in stored_name and "\\" not in stored_name
    picture = profile_client.get("/api/profile/picture")
    assert picture.status_code == 200
    assert picture.headers["cache-control"] == "private, no-store"
    assert picture.headers["x-content-type-options"] == "nosniff"
    assert picture.headers["content-type"] == content_type
    cleaned = Image.open(BytesIO(picture.content))
    assert not cleaned.getexif()
    assert "Synthetic location metadata" not in picture.content.decode("latin-1")


def test_image_upload_validates_actual_format_not_filename(profile_client):
    assert register(profile_client).status_code == 201
    response = upload(profile_client, image_bytes("PNG"), "not-a-jpeg.jpg", "image/jpeg", csrf_headers(profile_client))
    assert response.status_code == 200
    picture = profile_client.get("/api/profile/picture")
    assert picture.headers["content-type"] == "image/png"


@pytest.mark.parametrize(
    "data,filename,content_type",
    [
        (b"<svg xmlns='http://www.w3.org/2000/svg'></svg>", "avatar.svg", "image/svg+xml"),
        (b"not an image", "avatar.png", "image/png"),
        (b"\x89PNG\r\n\x1a\nmalformed", "avatar.png", "image/png"),
        ("OVERSIZED", "large.png", "image/png"),
        ("DIMENSION", "wide.png", "image/png"),
    ],
)
def test_invalid_svg_malformed_and_oversized_uploads_are_rejected(
    profile_client, data, filename, content_type
):
    assert register(profile_client).status_code == 201
    if data == "OVERSIZED":
        data = b"x" * (MAX_IMAGE_BYTES + 1)
    elif data == "DIMENSION":
        data = image_bytes(size=(6001, 1))
    response = upload(profile_client, data, filename, content_type, csrf_headers(profile_client))
    assert response.status_code == 400
    assert response.json()["detail"]
    assert profile_client.get("/api/profile/me").json()["has_profile_picture"] is False


def test_replacing_and_removing_picture_deletes_old_file(profile_client, database, tmp_path):
    assert register(profile_client).status_code == 201
    headers = csrf_headers(profile_client)
    assert upload(profile_client, image_bytes(), headers=headers).status_code == 200
    _, Session = database
    with Session() as db:
        user = db.scalar(select(User).where(User.username == "profile_user"))
        first_name = user.avatar_path
    storage = tmp_path / "private-profile-files"
    first_path = storage / first_name
    assert first_path.is_file()

    assert upload(profile_client, image_bytes("WEBP"), "new.webp", "image/webp", csrf_headers(profile_client)).status_code == 200
    assert not first_path.exists()
    with Session() as db:
        user = db.scalar(select(User).where(User.username == "profile_user"))
        second_name = user.avatar_path
    second_path = storage / second_name
    assert second_name != first_name and second_path.is_file()

    removed = profile_client.delete("/api/profile/picture", headers=csrf_headers(profile_client))
    assert removed.status_code == 200
    assert removed.json()["has_profile_picture"] is False
    assert not second_path.exists()
    assert profile_client.get("/api/profile/picture").status_code == 404


def test_profile_picture_is_owner_private_and_csrf_protected(profile_client):
    assert register(profile_client).status_code == 201
    assert upload(profile_client, image_bytes(), headers=csrf_headers(profile_client)).status_code == 200
    assert upload(profile_client, image_bytes(), headers={}).status_code == 403
    assert profile_client.patch("/api/profile/me", json={"bio": "A bio"}).status_code == 403
    assert profile_client.delete("/api/profile/picture").status_code == 403

    other = TestClient(app)
    other.headers.update({"Origin": "http://127.0.0.1:5173"})
    assert register(other, "other_profile").status_code == 201
    assert other.get("/api/profile/picture").status_code == 404
    assert other.get("/api/profile/users/1").status_code == 404


@pytest.mark.parametrize("method", ["PATCH", "PUT", "DELETE"])
def test_profile_write_methods_are_available_to_trusted_frontend(profile_client, method):
    assert register(profile_client).status_code == 201
    response = profile_client.options(
        "/api/profile/me",
        headers={
            "Origin": "http://127.0.0.1:5173",
            "Access-Control-Request-Method": method,
            "Access-Control-Request-Headers": "content-type,x-csrf-token",
        },
    )
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"
    assert method in response.headers["access-control-allow-methods"]
