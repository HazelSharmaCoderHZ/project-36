import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text

from backend.auth.routes import router as auth_router
from backend.database.config import engine
from backend.profiles.routes import router as profile_router
from backend.posts.routes import router as posts_router
from backend.social.routes import router as social_router
from backend.settings.routes import router as settings_router
from backend.notifications.routes import router as notifications_router
from backend.beforepost.routes import router as beforepost_router
from backend.commentpilot.routes import router as commentpilot_router

app = FastAPI(title="Project 36 API", version="0.1.0")


@app.middleware("http")
async def disable_auth_response_caching(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/auth/"):
        response.headers["Cache-Control"] = "no-store"
    elif request.url.path.startswith("/api/beforepost/"):
        response.headers["Cache-Control"] = "private, no-store"
    elif request.url.path.startswith("/api/posts/") and "/commentpilot/" in request.url.path:
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["Vary"] = "Cookie"
    return response


@app.exception_handler(RequestValidationError)
async def safe_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
    # Pydantic errors include submitted input by default; never echo passwords.
    safe_errors = [
        {"loc": error.get("loc", ()), "msg": error.get("msg", "Invalid input."), "type": error.get("type", "value_error")}
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": safe_errors})

configured_origins = os.getenv("CORS_ORIGINS")
if os.getenv("APP_ENV", "development").casefold() == "production" and not configured_origins:
    raise RuntimeError("Set explicit trusted CORS_ORIGINS before running in production.")
origins = [
    origin.strip()
    for origin in (configured_origins or "http://127.0.0.1:5173,http://localhost:5173").split(",")
    if origin.strip()
]
if "*" in origins:
    raise RuntimeError("CORS_ORIGINS must contain explicit origins; wildcard origins are not allowed.")

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "X-CSRF-Token"],
)

app.include_router(auth_router, prefix="/api/auth", tags=["authentication"])
app.include_router(profile_router, prefix="/api/profile", tags=["profile"])
app.include_router(posts_router, prefix="/api/posts", tags=["posts"])
app.include_router(social_router, prefix="/api/social", tags=["social graph"])
app.include_router(settings_router, prefix="/api/settings", tags=["settings"])
app.include_router(notifications_router, prefix="/api/notifications", tags=["notifications"])
app.include_router(beforepost_router, prefix="/api/beforepost", tags=["BeforePost"])
app.include_router(commentpilot_router, prefix="/api/posts", tags=["CommentPilot"])


@app.get("/api/health")
def health() -> dict[str, str]:
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"status": "ok", "service": "project-36-api"}
