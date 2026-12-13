import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.auth.dependencies import get_current_user
from backend.auth.schemas import AuthMessage, CsrfResponse, LoginRequest, RegisterRequest, SafeUser
from backend.auth.security import (
    CSRF_COOKIE,
    SESSION_COOKIE,
    SESSION_TTL_SECONDS,
    cookie_samesite,
    cookie_secure,
    create_session_token,
    enforce_csrf,
    hash_password,
    login_limiter,
    verify_dummy_password,
    verify_password,
    trusted_origins,
    validate_auth_configuration,
)
from backend.database.config import get_db
from backend.models import User

router = APIRouter()
DbSession = Annotated[Session, Depends(get_db)]
CsrfHeader = Annotated[str | None, Header(alias="X-CSRF-Token")]


def set_session_cookie(response: Response, user_id: int) -> None:
    response.headers["Cache-Control"] = "no-store"
    response.set_cookie(
        key=SESSION_COOKIE,
        value=create_session_token(user_id),
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        secure=cookie_secure(),
        samesite=cookie_samesite(),
        path="/",
    )


def clear_auth_cookies(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    response.delete_cookie(SESSION_COOKIE, path="/", secure=cookie_secure(), httponly=True, samesite=cookie_samesite())
    response.delete_cookie(CSRF_COOKIE, path="/", secure=cookie_secure(), httponly=False, samesite=cookie_samesite())


@router.get("/csrf", response_model=CsrfResponse)
def get_csrf_token(request: Request, response: Response) -> CsrfResponse:
    response.headers["Cache-Control"] = "no-store"
    origin = request.headers.get("origin", "").rstrip("/")
    if origin not in trusted_origins():
        raise HTTPException(status_code=403, detail="Request could not be verified.")
    csrf_token = secrets.token_urlsafe(32)
    response.set_cookie(
        key=CSRF_COOKIE,
        value=csrf_token,
        max_age=SESSION_TTL_SECONDS,
        httponly=False,
        secure=cookie_secure(),
        samesite=cookie_samesite(),
        path="/",
    )
    return CsrfResponse(csrf_token=csrf_token)


@router.post("/register", response_model=SafeUser, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    response: Response,
    request: Request,
    db: DbSession,
    csrf_header: CsrfHeader = None,
) -> SafeUser:
    enforce_csrf(request, csrf_header)
    validate_auth_configuration()
    user = User(
        username=payload.username,
        email=payload.email,
        password_hash=hash_password(payload.password),
        display_name=payload.username,
    )
    db.add(user)
    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="An account could not be created with those details.",
        ) from None
    set_session_cookie(response, user.id)
    return SafeUser.from_user(user)


@router.post("/login", response_model=SafeUser)
def login(
    payload: LoginRequest,
    response: Response,
    request: Request,
    db: DbSession,
    csrf_header: CsrfHeader = None,
) -> SafeUser:
    enforce_csrf(request, csrf_header)
    validate_auth_configuration()
    client_key = request.client.host if request.client else "unknown"
    login_limiter.check(client_key)
    user = db.scalar(
        select(User).where(or_(User.username == payload.username_or_email, User.email == payload.username_or_email))
    )
    if user is None:
        verify_dummy_password(payload.password)
    if user is None or not verify_password(user.password_hash, payload.password):
        raise HTTPException(status_code=401, detail="Invalid username/email or password.")
    login_limiter.reset(client_key)
    set_session_cookie(response, user.id)
    return SafeUser.from_user(user)


@router.post("/logout", response_model=AuthMessage)
def logout(request: Request, response: Response, csrf_header: CsrfHeader = None) -> AuthMessage:
    enforce_csrf(request, csrf_header)
    clear_auth_cookies(response)
    return AuthMessage(message="Logged out")


@router.get("/me", response_model=SafeUser)
def me(response: Response, user: User = Depends(get_current_user)) -> SafeUser:
    response.headers["Cache-Control"] = "no-store"
    return SafeUser.from_user(user)
