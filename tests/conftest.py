import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect
from sqlalchemy.orm import sessionmaker

from backend.database.config import create_database_engine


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
    }
