import pytest
from fastapi.testclient import TestClient

from app import db
from app.auth import sessions
from app.main import app


@pytest.fixture
def db_path(tmp_path, monkeypatch):
    """A fresh, not yet created database location for each test."""
    path = tmp_path / "data" / "pm.db"
    monkeypatch.setattr(db, "DB_PATH", path)
    return path


@pytest.fixture
def client(db_path):
    """Test client with the app started, so the database is created and seeded."""
    sessions.clear()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def signed_in(client):
    response = client.post("/api/login", json={"username": "user", "password": "password"})
    assert response.status_code == 200
    return client
