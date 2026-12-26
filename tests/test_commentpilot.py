from datetime import datetime, timedelta, timezone
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import event, func, select

from backend.commentpilot.routes import analysis_limiter, get_intent_service, get_sentiment_service
from backend.main import app
from backend.models import AnalysisResult, Block, Comment, Follow, Notification, Post, User
from ml.sentiment_service import SentimentInputError
from tests.conftest import csrf_headers

ORIGIN = "http://127.0.0.1:5173"


@pytest.fixture(autouse=True)
def reset_commentpilot_limiter():
    analysis_limiter.clear()
    yield
    analysis_limiter.clear()


@pytest.fixture
def commentpilot_client(auth_client, tmp_path, monkeypatch):
    from backend.profiles import storage

    monkeypatch.setattr(storage, "upload_root", lambda category="profile": tmp_path / category)
    return auth_client


def register(client, username: str):
    response = client.post(
        "/api/auth/register",
        json={"username": username, "email": f"{username}@example.test", "password": "correct horse battery"},
        headers=csrf_headers(client),
    )
    assert response.status_code == 201, response.text
    return client.get("/api/profile/me").json()


def create_post(client):
    output = BytesIO()
    Image.new("RGB", (12, 12), (90, 80, 200)).save(output, format="PNG")
    response = client.post(
        "/api/posts",
        data={"caption": "Private CommentPilot test post"},
        files={"file": ("post.png", output.getvalue(), "image/png")},
        headers=csrf_headers(client),
    )
    assert response.status_code == 201, response.text
    return response.json()


def add_comment(Session, post_id: int, author_id: int, body: str, created_at=None):
    with Session() as db:
        comment = Comment(
            post_id=post_id,
            author_id=author_id,
            body=body,
            created_at=created_at or datetime.now(timezone.utc),
        )
        db.add(comment)
        db.commit()
        db.refresh(comment)
        return comment.id


def analyze(client, post_id, *, headers=None):
    return client.post(
        f"/api/posts/{post_id}/commentpilot/analyze",
        headers=headers if headers is not None else csrf_headers(client),
    )


def test_owner_analysis_aggregates_visible_comments_without_writes(commentpilot_client, database):
    owner = register(commentpilot_client, "pilot_owner")
    post = create_post(commentpilot_client)
    _, Session = database
    bodies = [
        "I love this, wonderful work!",
        "The package arrived today.",
        "This is awful and I hate it.",
    ]
    ids = [add_comment(Session, post["id"], owner["id"], body) for body in bodies]

    with Session() as db:
        before = {
            model.__tablename__: db.scalar(select(func.count()).select_from(model))
            for model in (Post, Comment, Notification, AnalysisResult)
        }
    engine, _ = database
    statements = []

    def record_write(_connection, _cursor, statement, _parameters, _context, _many):
        operation = statement.lstrip().split(None, 1)[0].upper()
        if operation in {"INSERT", "UPDATE", "DELETE", "REPLACE", "CREATE", "ALTER", "DROP"}:
            statements.append(operation)

    event.listen(engine, "before_cursor_execute", record_write)
    try:
        response = analyze(commentpilot_client, post["id"])
    finally:
        event.remove(engine, "before_cursor_execute", record_write)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "private, no-store"
    assert "Cookie" in response.headers["vary"]
    result = response.json()
    assert result["total_eligible_comments"] == result["analyzed_comments"] == 3
    assert result["complete"] is True and result["selection_method"] is None
    assert [item["comment_id"] for item in result["comments"]] == ids
    assert [item["sentiment"] for item in result["comments"]] == ["positive", "neutral", "negative"]
    assert result["distribution"] == {
        "positive": {"count": 1, "percentage": 33.3},
        "neutral": {"count": 1, "percentage": 33.3},
        "negative": {"count": 1, "percentage": 33.3},
    }
    assert result["engine"] == "VADER" and result["engine_version"] == "3.3.2"
    assert "largest groups were tied across positive, neutral, negative" in result["summary"]
    assert result["primary_intent_distribution"]["Appreciation"]["count"] == 1
    assert result["primary_intent_distribution"]["Complaint"]["count"] == 0
    assert result["primary_intent_distribution"]["General"]["count"] == 2
    assert result["question_count"] == result["suggestion_count"] == 0
    assert result["complaint_count"] == 0
    assert "Within the analyzed comments" in result["actionable_summary"]
    assert result["intent_engine"] == "ViblyRuleBasedIntent"
    assert "email" not in response.text and "password_hash" not in response.text
    assert statements == []

    with Session() as db:
        after = {
            model.__tablename__: db.scalar(select(func.count()).select_from(model))
            for model in (Post, Comment, Notification, AnalysisResult)
        }
    assert after == before


def test_requires_authentication_csrf_and_owner_even_for_private_posts(commentpilot_client, database):
    unauthenticated = analyze(commentpilot_client, 1)
    assert unauthenticated.status_code == 401
    assert unauthenticated.headers["cache-control"] == "private, no-store"

    owner = register(commentpilot_client, "pilot_private_owner")
    post = create_post(commentpilot_client)
    assert analyze(commentpilot_client, post["id"], headers={"Origin": ORIGIN}).status_code == 403
    assert analyze(commentpilot_client, post["id"], headers={**csrf_headers(commentpilot_client), "X-CSRF-Token": "invalid"}).status_code == 403

    other = TestClient(app)
    other.headers.update({"Origin": ORIGIN})
    other_user = register(other, "pilot_other_user")
    _, Session = database
    with Session() as db:
        db.add(Follow(follower_id=other_user["id"], followed_id=owner["id"], state="accepted"))
        db.commit()
    denied = analyze(other, post["id"])
    assert denied.status_code == 404
    assert denied.json()["detail"] == "Post not found."
    assert "Private CommentPilot test post" not in denied.text
    assert analyze(commentpilot_client, 999_999).status_code == 404


def test_comments_from_accounts_blocked_in_either_direction_are_excluded(commentpilot_client, database):
    owner = register(commentpilot_client, "pilot_block_owner")
    post = create_post(commentpilot_client)
    _, Session = database
    blocked_by_owner = TestClient(app)
    blocked_by_owner.headers.update({"Origin": ORIGIN})
    first = register(blocked_by_owner, "pilot_blocked_by_owner")
    blocked_owner = TestClient(app)
    blocked_owner.headers.update({"Origin": ORIGIN})
    second = register(blocked_owner, "pilot_blocked_owner")

    keep_id = add_comment(Session, post["id"], owner["id"], "This remains visible and good.")
    add_comment(Session, post["id"], first["id"], "This blocked comment is positive.")
    add_comment(Session, post["id"], second["id"], "This reverse-blocked comment is negative.")
    with Session() as db:
        db.add_all([
            Block(blocker_id=owner["id"], blocked_id=first["id"]),
            Block(blocker_id=second["id"], blocked_id=owner["id"]),
        ])
        db.commit()

    result = analyze(commentpilot_client, post["id"]).json()
    assert result["total_eligible_comments"] == result["analyzed_comments"] == 1
    assert [item["comment_id"] for item in result["comments"]] == [keep_id]
    assert result["distribution"]["positive"]["count"] == 1


def test_empty_comment_set_and_unavailable_comment_sets_are_safe(commentpilot_client):
    register(commentpilot_client, "pilot_empty_owner")
    post = create_post(commentpilot_client)
    result = analyze(commentpilot_client, post["id"])
    assert result.status_code == 200
    body = result.json()
    assert body["total_eligible_comments"] == body["analyzed_comments"] == 0
    assert body["comments"] == []
    assert all(item == {"count": 0, "percentage": 0.0} for item in body["distribution"].values())
    assert all(item == {"count": 0, "percentage": 0.0} for item in body["primary_intent_distribution"].values())
    assert all(item == {"count": 0, "percentage": 0.0} for item in body["detected_intent_distribution"].values())
    assert body["question_count"] == body["suggestion_count"] == body["complaint_count"] == 0
    assert body["summary"] == "No eligible comments are available to analyze."
    assert "no intent review summary" in body["actionable_summary"]


def test_intent_aggregation_separates_primary_and_overlapping_category_counts(commentpilot_client, database):
    owner = register(commentpilot_client, "pilot_intent_owner")
    post = create_post(commentpilot_client)
    _, Session = database
    bodies = [
        "Could you add captions?",
        "Why does the upload keep freezing? Thanks for looking into this.",
        "Thank you, this makes posting easier.",
        "A photo from the park.",
    ]
    for body in bodies:
        add_comment(Session, post["id"], owner["id"], body)
    response = analyze(commentpilot_client, post["id"])
    assert response.status_code == 200
    result = response.json()
    assert result["analyzed_comments"] == 4
    assert result["primary_intent_distribution"]["Suggestion"] == {"count": 1, "percentage": 25.0}
    assert result["primary_intent_distribution"]["Question"] == {"count": 1, "percentage": 25.0}
    assert result["primary_intent_distribution"]["Appreciation"] == {"count": 1, "percentage": 25.0}
    assert result["primary_intent_distribution"]["General"] == {"count": 1, "percentage": 25.0}
    assert result["primary_intent_distribution"]["Complaint"] == {"count": 0, "percentage": 0.0}
    assert result["question_count"] == result["detected_intent_distribution"]["Question"]["count"] == 2
    assert result["suggestion_count"] == result["detected_intent_distribution"]["Suggestion"]["count"] == 1
    assert result["complaint_count"] == result["detected_intent_distribution"]["Complaint"]["count"] == 1
    comment_results = result["comments"]
    assert comment_results[0]["primary_intent"] == "Suggestion"
    assert "Question" in comment_results[0]["additional_intents"]
    assert comment_results[1]["primary_intent"] == "Question"
    assert "Complaint" in comment_results[1]["additional_intents"]
    assert "Appreciation" in comment_results[1]["additional_intents"]
    assert "Counts can overlap" in result["actionable_summary"] or "can overlap" in result["actionable_summary"]


def test_analysis_is_bounded_and_discloses_deterministic_partial_selection(commentpilot_client, database, monkeypatch):
    from datetime import datetime, timezone

    register(commentpilot_client, "pilot_large_owner")
    post = create_post(commentpilot_client)
    _, Session = database
    base = datetime(2025, 1, 1, tzinfo=timezone.utc)
    with Session() as db:
        owner = db.scalar(select(User).where(User.username == "pilot_large_owner"))
        db.add_all([
            Comment(post_id=post["id"], author_id=owner.id, body=f"synthetic body {index}", created_at=base + timedelta(seconds=index))
            for index in range(501)
        ])
        db.commit()

    class FakeService:
        engine_info = {"engine_version": "test-version"}

        def analyze_batch(self, texts):
            assert len(texts) == 500
            return [{"label": "neutral"} for _ in texts]

    class FakeIntentService:
        def analyze_batch(self, texts):
            assert len(texts) == 500
            return [{"primary_intent": "General", "additional_intents": [], "detected_intents": ["General"]} for _ in texts]

    app.dependency_overrides[get_sentiment_service] = lambda: FakeService()
    app.dependency_overrides[get_intent_service] = lambda: FakeIntentService()
    try:
        response = analyze(commentpilot_client, post["id"])
    finally:
        app.dependency_overrides.pop(get_sentiment_service, None)
        app.dependency_overrides.pop(get_intent_service, None)
    assert response.status_code == 200
    result = response.json()
    assert result["total_eligible_comments"] == 501
    assert result["analyzed_comments"] == 500
    assert result["complete"] is False
    assert result["selection_method"] == "oldest_first_created_at_then_comment_id"
    assert "oldest 500 eligible comments" in result["summary"]
    assert "501" not in result["summary"]
    assert "the selected oldest 500 eligible comments (500 analyzed)" in result["summary"]
    assert result["distribution"]["neutral"] == {"count": 500, "percentage": 100.0}
    assert result["primary_intent_distribution"]["General"] == {"count": 500, "percentage": 100.0}
    assert "analyzed oldest 500-comment subset" in result["actionable_summary"]
    assert [item["body"] for item in result["comments"]][0] == "synthetic body 0"
    assert [item["body"] for item in result["comments"]][-1] == "synthetic body 499"


def test_rate_limit_and_safe_service_error_do_not_echo_or_log_comment_text(commentpilot_client, database, caplog):
    owner = register(commentpilot_client, "pilot_limit_owner")
    post = create_post(commentpilot_client)
    monkeypatch_limiter = analysis_limiter.limit
    analysis_limiter.limit = 1
    try:
        assert analyze(commentpilot_client, post["id"]).status_code == 200
        limited = analyze(commentpilot_client, post["id"])
        assert limited.status_code == 429
        assert limited.headers["retry-after"] == "60"
        assert limited.headers["cache-control"] == "private, no-store"
    finally:
        analysis_limiter.limit = monkeypatch_limiter

    analysis_limiter.clear()
    private_text = "PRIVATE_COMMENT_TEXT_must_not_be_logged"
    _, Session = database
    add_comment(Session, post["id"], owner["id"], "A private comment exists.")
    # An invalid engine input is handled by the route without exposing text in the error.
    class InvalidService:
        engine_info = {"engine_version": "test-version"}

        def analyze_batch(self, _texts):
            raise SentimentInputError(private_text)

    app.dependency_overrides[get_sentiment_service] = lambda: InvalidService()
    try:
        response = analyze(commentpilot_client, post["id"])
    finally:
        app.dependency_overrides.pop(get_sentiment_service, None)
    assert response.status_code == 503
    assert private_text not in response.text
    assert private_text not in caplog.text
