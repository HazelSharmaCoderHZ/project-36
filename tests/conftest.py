import secrets

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlalchemy.orm import sessionmaker

from backend.auth.security import login_limiter
from backend.database.config import create_database_engine
from backend.database.config import get_db
from backend.main import app


@pytest.fixture
def database(tmp_path, monkeypatch):
    db_path = tmp_path / "isolated-vibly.sqlite3"
    monkeypatch.setenv("DATABASE_PATH", str(db_path))
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    engine = create_database_engine(f"sqlite+pysqlite:///{db_path.as_posix()}")
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    yield engine, Session
    engine.dispose()


@pytest.fixture
def expected_tables():
    return {
        "alembic_version", "users", "posts", "comments", "likes", "follows",
        "saved_posts", "reports", "blocks", "analysis_results",
        "notifications",
    }


@pytest.fixture
def auth_client(database, monkeypatch):
    _, Session = database
    monkeypatch.setenv("VIBLY_JWT_SECRET", secrets.token_urlsafe(48))
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("AUTH_COOKIE_SECURE", "false")
    login_limiter.clear()

    def override_database():
        with Session() as session:
            yield session

    app.dependency_overrides[get_db] = override_database
    with TestClient(app) as client:
        client.headers.update({"Origin": "http://127.0.0.1:5173"})
        yield client
    app.dependency_overrides.pop(get_db, None)
    login_limiter.clear()


def csrf_headers(client):
    response = client.get("/api/auth/csrf")
    assert response.status_code == 200
    return {"X-CSRF-Token": response.json()["csrf_token"]}
