from fastapi.testclient import TestClient

from backend import main
from backend.database.config import create_database_engine


def test_health_returns_ok_status(tmp_path, monkeypatch) -> None:
    db_engine = create_database_engine(f"sqlite+pysqlite:///{(tmp_path / 'health.sqlite3').as_posix()}")
    monkeypatch.setattr(main, "engine", db_engine)
    try:
        with TestClient(main.app) as client:
            response = client.get("/api/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok", "service": "project-36-api"}
    finally:
        db_engine.dispose()
