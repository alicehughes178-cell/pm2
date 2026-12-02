from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_hello_api():
    response = client.get("/api/hello")
    assert response.status_code == 200
    assert response.json() == {"message": "Hello from the API"}


def test_index_serves_built_frontend():
    response = client.get("/")
    assert response.status_code == 200
    assert "Kanban Studio" in response.text


def test_unknown_api_route_is_not_the_frontend():
    response = client.get("/api/does-not-exist")
    assert response.status_code == 404
