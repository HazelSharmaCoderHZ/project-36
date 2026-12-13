from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from backend.auth.security import SESSION_COOKIE, create_session_token, password_hasher
from backend.models import User
from tests.conftest import csrf_headers


def register(client, username="sample_user", email="sample@example.test", password="correct horse battery"):
    return client.post(
        "/api/auth/register",
        json={"username": username, "email": email, "password": password},
        headers=csrf_headers(client),
    )


def test_successful_registration_sets_private_session_and_hashes_password(auth_client, database):
    response = register(auth_client, username=" Sample_User ", email="Sample@Example.Test")
    assert response.status_code == 201
    assert response.json() == {"id": 1, "username": "sample_user", "display_name": "sample_user"}
    assert "email" not in response.json()
    assert "password_hash" not in response.json()
    cookies = response.headers.get_list("set-cookie")
    session_cookie = next(cookie for cookie in cookies if cookie.startswith(f"{SESSION_COOKIE}="))
    assert "httponly" in session_cookie.lower()
    assert "samesite=lax" in session_cookie.lower()
    assert "max-age=1800" in session_cookie.lower()
    assert "secure" not in session_cookie.lower()
    _, Session = database
    with Session() as db:
        user = db.scalar(select(User).where(User.username == "sample_user"))
        assert user.password_hash.startswith("$argon2id$")
        assert password_hasher.verify(user.password_hash, "correct horse battery")
        assert "correct horse battery" not in user.password_hash


@pytest.mark.parametrize(
    ("username", "email"),
    [("sample_user", "other@example.test"), ("another_user", "sample@example.test")],
)
def test_duplicate_username_or_email_is_rejected(auth_client, username, email):
    assert register(auth_client).status_code == 201
    response = register(auth_client, username=username, email=email)
    assert response.status_code == 409
    assert response.json()["detail"] == "An account could not be created with those details."


@pytest.mark.parametrize(
    "payload",
    [
        {"username": "x!", "email": "valid@example.test", "password": "correct horse battery"},
        {"username": "valid_name", "email": "invalid", "password": "correct horse battery"},
        {"username": "valid_name", "email": "valid@example.test", "password": "short"},
    ],
)
def test_invalid_registration_inputs_are_rejected_without_echoing_password(auth_client, payload):
    response = auth_client.post("/api/auth/register", json=payload, headers=csrf_headers(auth_client))
    assert response.status_code == 422
    assert all("input" not in error for error in response.json()["detail"])


def test_successful_login_accepts_normalized_email_and_returns_safe_profile(auth_client):
    assert register(auth_client).status_code == 201
    auth_client.cookies.clear()
    response = auth_client.post(
        "/api/auth/login",
        json={"username_or_email": " SAMPLE@EXAMPLE.TEST ", "password": "correct horse battery"},
        headers=csrf_headers(auth_client),
    )
    assert response.status_code == 200
    assert response.json()["username"] == "sample_user"
    assert "email" not in response.json()


def test_incorrect_credentials_use_generic_error(auth_client):
    response = auth_client.post(
        "/api/auth/login",
        json={"username_or_email": "unknown@example.test", "password": "not the right password"},
        headers=csrf_headers(auth_client),
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid username/email or password."


def test_me_requires_valid_session_and_returns_safe_account(auth_client):
    assert auth_client.get("/api/auth/me").status_code == 401
    register(auth_client)
    response = auth_client.get("/api/auth/me")
    assert response.status_code == 200
    assert response.json()["username"] == "sample_user"
    assert "email" not in response.json()
    assert "password_hash" not in response.json()


@pytest.mark.parametrize("expired", [False, True])
def test_invalid_or_expired_tokens_are_rejected(auth_client, expired):
    now = datetime.now(timezone.utc)
    token = create_session_token(1, now=now - timedelta(hours=1) if expired else now)
    auth_client.cookies.set(SESSION_COOKIE, token)
    assert auth_client.get("/api/auth/me").status_code == 401
    auth_client.cookies.set(SESSION_COOKIE, "malformed.token.value")
    assert auth_client.get("/api/auth/me").status_code == 401


def test_logout_clears_session_cookie_and_protects_me(auth_client):
    register(auth_client)
    response = auth_client.post("/api/auth/logout", headers=csrf_headers(auth_client))
    assert response.status_code == 200
    cookie = next(cookie for cookie in response.headers.get_list("set-cookie") if cookie.startswith(f"{SESSION_COOKIE}="))
    assert "max-age=0" in cookie.lower()
    assert auth_client.get("/api/auth/me").status_code == 401


def test_csrf_requires_token_and_trusted_origin(auth_client):
    register_without_token = auth_client.post(
        "/api/auth/register",
        json={"username": "fresh_user", "email": "fresh@example.test", "password": "correct horse battery"},
    )
    assert register_without_token.status_code == 403
    missing = auth_client.post("/api/auth/logout", headers={"Origin": "http://127.0.0.1:5173"})
    assert missing.status_code == 403
    headers = csrf_headers(auth_client)
    mismatch = dict(headers)
    mismatch["X-CSRF-Token"] = "not-the-cookie-token"
    assert auth_client.post("/api/auth/logout", headers=mismatch).status_code == 403
    headers["Origin"] = "https://untrusted.example"
    denied = auth_client.post("/api/auth/logout", headers=headers)
    assert denied.status_code == 403


def test_production_cookie_policy_always_enables_secure(monkeypatch):
    from backend.auth.security import cookie_secure

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("AUTH_COOKIE_SECURE", "false")
    assert cookie_secure() is True


def test_login_rate_limit_returns_429(auth_client):
    for _ in range(5):
        response = auth_client.post(
            "/api/auth/login",
            json={"username_or_email": "nobody", "password": "wrong password"},
            headers=csrf_headers(auth_client),
        )
        assert response.status_code == 401
    blocked = auth_client.post(
        "/api/auth/login",
        json={"username_or_email": "nobody", "password": "wrong password"},
        headers=csrf_headers(auth_client),
    )
    assert blocked.status_code == 429
    assert blocked.headers["retry-after"] == "60"


def test_credentialed_cors_allows_only_configured_origin(auth_client):
    allowed = auth_client.options(
        "/api/auth/me",
        headers={
            "Origin": "http://127.0.0.1:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,x-csrf-token",
        },
    )
    assert allowed.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"
    assert allowed.headers["access-control-allow-credentials"] == "true"
    denied = auth_client.options(
        "/api/auth/me",
        headers={"Origin": "https://untrusted.example", "Access-Control-Request-Method": "POST"},
    )
    assert "access-control-allow-origin" not in denied.headers
