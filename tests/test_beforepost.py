from __future__ import annotations

from io import BytesIO

import pytest
from PIL import Image
from sqlalchemy import func, select

from backend.beforepost.routes import analysis_limiter
from backend.models import AnalysisResult, Comment, Notification, Post
from tests.conftest import csrf_headers


@pytest.fixture(autouse=True)
def reset_analysis_limiter():
    analysis_limiter.clear()
    yield
    analysis_limiter.clear()


def register(client, username: str) -> dict:
    response = client.post(
        "/api/auth/register",
        json={"username": username, "email": f"{username}@example.test", "password": "correct horse battery"},
        headers=csrf_headers(client),
    )
    assert response.status_code == 201
    return response.json()


@pytest.mark.parametrize(
    ("caption", "expected"),
    [
        ("This is wonderful, I love it! 😍", "positive"),
        ("The package contains two cables.", "neutral"),
        ("This is awful and frustrating.", "negative"),
    ],
)
def test_analyze_caption_returns_safe_vader_result_without_persistence(auth_client, database, caption, expected):
    account = register(auth_client, "beforepost_author")
    assert auth_client.get("/api/settings/privacy").json()["is_private"] is True

    response = auth_client.post(
        "/api/beforepost/analyze", json={"caption": caption}, headers=csrf_headers(auth_client)
    )
    assert response.status_code == 200
    result = response.json()
    assert result["label"] == expected
    assert -1 <= result["compound"] <= 1
    assert set(result["scores"]) == {"positive", "neutral", "negative"}
    assert all(0 <= score <= 1 for score in result["scores"].values())
    assert result["engine"] == "VADER"
    assert result["engine_version"] == "3.3.2"
    assert "reader" in result["explanation"]
    assert "probabilities" in result["explanation"]
    assert caption not in response.text
    assert response.headers["cache-control"] == "private, no-store"

    _, Session = database
    with Session() as db:
        assert db.scalar(select(func.count(Post.id))) == 0
        assert db.scalar(select(func.count(Comment.id))) == 0
        assert db.scalar(select(func.count(Notification.id))) == 0
        assert db.scalar(select(func.count(AnalysisResult.id))) == 0


def test_analyze_caption_requires_session_and_csrf(auth_client):
    token = csrf_headers(auth_client)
    unauthenticated = auth_client.post("/api/beforepost/analyze", json={"caption": "A private draft"}, headers=token)
    assert unauthenticated.status_code == 401
    assert unauthenticated.headers["cache-control"] == "private, no-store"

    register(auth_client, "csrf_author")
    assert auth_client.post("/api/beforepost/analyze", json={"caption": "A private draft"}).status_code == 403


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"caption": ""},
        {"caption": " \t\n"},
        {"caption": 12},
        {"caption": None},
        {"caption": "draft\x00hidden"},
        {"caption": "private marker " + ("x" * 2_201)},
        {"caption": "valid", "unexpected": "no"},
    ],
)
def test_analyze_caption_rejects_invalid_input_without_echoing_text(auth_client, payload):
    register(auth_client, "validation_author")
    response = auth_client.post(
        "/api/beforepost/analyze", json=payload, headers=csrf_headers(auth_client)
    )
    assert response.status_code == 422
    assert response.headers["cache-control"] == "private, no-store"
    assert "private marker" not in response.text
    assert "draft" not in response.text


def test_analyze_caption_rejects_malformed_json_safely(auth_client):
    register(auth_client, "malformed_author")
    response = auth_client.post(
        "/api/beforepost/analyze",
        content='{"caption": "private draft",',
        headers={**csrf_headers(auth_client), "Content-Type": "application/json"},
    )
    assert response.status_code == 422
    assert "private draft" not in response.text


def test_analysis_rate_limit_is_per_authenticated_account(auth_client, monkeypatch):
    analysis_limiter.clear()
    monkeypatch.setattr(analysis_limiter, "limit", 1)
    register(auth_client, "limited_author")
    request = lambda client: client.post(
        "/api/beforepost/analyze", json={"caption": "A useful draft."}, headers=csrf_headers(client)
    )
    assert request(auth_client).status_code == 200
    limited = request(auth_client)
    assert limited.status_code == 429
    assert limited.headers["retry-after"] == "60"

    from fastapi.testclient import TestClient
    from backend.main import app

    another = TestClient(app)
    another.headers.update({"Origin": "http://127.0.0.1:5173"})
    register(another, "other_author")
    assert request(another).status_code == 200
    analysis_limiter.clear()


def test_post_publishing_does_not_require_beforepost_analysis(auth_client):
    register(auth_client, "publish_without_analysis")
    content = BytesIO()
    Image.new("RGB", (8, 8), (90, 80, 200)).save(content, format="PNG")
    response = auth_client.post(
        "/api/posts",
        data={"caption": "Published without a preview."},
        files={"file": ("post.png", content.getvalue(), "image/png")},
        headers=csrf_headers(auth_client),
    )
    assert response.status_code == 201
    assert response.json()["caption"] == "Published without a preview."
