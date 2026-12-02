from fastapi.testclient import TestClient

from app.auth import sessions
from app.main import app

GOOD = {"username": "user", "password": "password"}


def make_client():
    sessions.clear()
    return TestClient(app)


def test_login_success_sets_cookie_and_me_works():
    client = make_client()
    response = client.post("/api/login", json=GOOD)
    assert response.status_code == 200
    assert response.json() == {"username": "user"}
    assert "session" in response.cookies
    assert "httponly" in response.headers["set-cookie"].lower()

    me = client.get("/api/me")
    assert me.status_code == 200
    assert me.json() == {"username": "user"}


def test_login_wrong_password_rejected():
    client = make_client()
    response = client.post("/api/login", json={"username": "user", "password": "nope"})
    assert response.status_code == 401
    assert "session" not in response.cookies
    assert client.get("/api/me").status_code == 401


def test_login_wrong_username_rejected():
    client = make_client()
    response = client.post("/api/login", json={"username": "other", "password": "password"})
    assert response.status_code == 401


def test_login_missing_fields_rejected():
    client = make_client()
    assert client.post("/api/login", json={"username": "user"}).status_code == 422


def test_me_without_cookie_is_unauthorised():
    client = make_client()
    assert client.get("/api/me").status_code == 401


def test_me_with_unknown_token_is_unauthorised():
    client = make_client()
    client.cookies.set("session", "not-a-real-token")
    assert client.get("/api/me").status_code == 401


def test_logout_invalidates_session():
    client = make_client()
    client.post("/api/login", json=GOOD)
    token = client.cookies.get("session")

    assert client.post("/api/logout").status_code == 200
    assert client.get("/api/me").status_code == 401

    # The old token must not work even if replayed
    replay = TestClient(app)
    replay.cookies.set("session", token)
    assert replay.get("/api/me").status_code == 401


def test_logout_without_session_is_ok():
    client = make_client()
    assert client.post("/api/logout").status_code == 200


def test_each_login_gets_its_own_session():
    sessions.clear()
    a, b = TestClient(app), TestClient(app)
    a.post("/api/login", json=GOOD)
    b.post("/api/login", json=GOOD)
    assert a.cookies.get("session") != b.cookies.get("session")
    a.post("/api/logout")
    assert a.get("/api/me").status_code == 401
    assert b.get("/api/me").status_code == 200
