import hmac
import os
import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import HTTPException, Request, status

SESSION_COOKIE = "vibly_session"
CSRF_COOKIE = "vibly_csrf"
SESSION_TTL_SECONDS = 30 * 60
ALGORITHM = "HS256"
ISSUER = "vibly-api"
AUDIENCE = "vibly-web"

password_hasher = PasswordHasher(type=Type.ID, memory_cost=19_456, time_cost=2, parallelism=1)
# A process-local dummy hash keeps unknown usernames on the Argon2 verification path.
_dummy_hash = password_hasher.hash(secrets.token_urlsafe(32))


def signing_secret() -> str:
    secret = os.getenv("VIBLY_JWT_SECRET", "")
    if len(secret) < 32:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured. Set VIBLY_JWT_SECRET.",
        )
    return secret


def cookie_secure() -> bool:
    if os.getenv("APP_ENV", "development").casefold() == "production":
        return True
    configured = os.getenv("AUTH_COOKIE_SECURE")
    if configured is not None:
        return configured.casefold() in {"1", "true", "yes"}
    return False


def cookie_samesite() -> str:
    value = os.getenv("AUTH_COOKIE_SAMESITE", "lax").casefold()
    if value not in {"lax", "strict", "none"}:
        raise HTTPException(status_code=503, detail="Authentication cookie settings are invalid.")
    if value == "none" and not cookie_secure():
        raise HTTPException(status_code=503, detail="SameSite=None requires secure cookies.")
    return value


def validate_auth_configuration() -> None:
    signing_secret()
    cookie_secure()
    cookie_samesite()


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(stored_hash: str, password: str) -> bool:
    try:
        return password_hasher.verify(stored_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def verify_dummy_password(password: str) -> None:
    verify_password(_dummy_hash, password)


def create_session_token(user_id: int, *, now: datetime | None = None) -> str:
    issued = now or datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(user_id),
            "iat": issued,
            "exp": issued + timedelta(seconds=SESSION_TTL_SECONDS),
            "jti": secrets.token_urlsafe(18),
            "iss": ISSUER,
            "aud": AUDIENCE,
        },
        signing_secret(),
        algorithm=ALGORITHM,
    )


def decode_session_token(token: str) -> int:
    try:
        claims = jwt.decode(
            token,
            signing_secret(),
            algorithms=[ALGORITHM],
            issuer=ISSUER,
            audience=AUDIENCE,
            options={"require": ["exp", "iat", "sub", "jti", "iss", "aud"]},
        )
        user_id = int(claims["sub"])
        if user_id < 1:
            raise ValueError
        return user_id
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Authentication required.") from None


def csrf_token_matches(cookie_token: str | None, header_token: str | None) -> bool:
    return bool(cookie_token and header_token and hmac.compare_digest(cookie_token, header_token))


def trusted_origins() -> set[str]:
    return {
        item.strip().rstrip("/")
        for item in os.getenv(
            "CORS_ORIGINS", "http://127.0.0.1:5173,http://localhost:5173"
        ).split(",")
        if item.strip()
    }


def enforce_csrf(request: Request, header_token: str | None) -> None:
    origin = request.headers.get("origin", "").rstrip("/")
    if origin not in trusted_origins() or not csrf_token_matches(
        request.cookies.get(CSRF_COOKIE), header_token
    ):
        raise HTTPException(status_code=403, detail="Request could not be verified.")


class LoginRateLimiter:
    def __init__(self, limit: int = 5, window_seconds: int = 60) -> None:
        self.limit = limit
        self.window_seconds = window_seconds
        self._attempts: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str, now: float | None = None) -> None:
        current = time.monotonic() if now is None else now
        with self._lock:
            for address in list(self._attempts):
                queue = self._attempts[address]
                while queue and current - queue[0] >= self.window_seconds:
                    queue.popleft()
                if not queue:
                    self._attempts.pop(address, None)
            queue = self._attempts[key]
            if len(queue) >= self.limit:
                raise HTTPException(
                    status_code=429,
                    detail="Too many login attempts. Try again shortly.",
                    headers={"Retry-After": str(self.window_seconds)},
                )
            queue.append(current)

    def reset(self, key: str) -> None:
        with self._lock:
            self._attempts.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._attempts.clear()


login_limiter = LoginRateLimiter()
