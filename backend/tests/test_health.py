from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app import main

client = TestClient(main.app)


def test_health() -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_database_health() -> None:
    response = client.get("/api/health/database")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_database_health_when_database_is_down(monkeypatch) -> None:
    # Nothing listens on port 1, so this connection always fails.
    offline = create_engine("postgresql+psycopg://nobody@127.0.0.1:1/none")
    monkeypatch.setattr(main, "engine", offline)

    response = client.get("/api/health/database")

    assert response.status_code == 503
    assert response.json()["error"]["message"] == "Database not available"
