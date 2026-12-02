import secrets

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from pydantic import BaseModel

# MVP: a single hardcoded user. Sessions are kept in memory, so they are lost
# when the server restarts.
USERNAME = "user"
PASSWORD = "password"
COOKIE_NAME = "session"

sessions: dict[str, str] = {}

router = APIRouter(prefix="/api")


class Credentials(BaseModel):
    username: str
    password: str


def current_user(session: str | None = Cookie(default=None)) -> str:
    username = sessions.get(session) if session else None
    if username is None:
        raise HTTPException(status_code=401, detail="Not signed in")
    return username


@router.post("/login")
def login(credentials: Credentials, response: Response):
    valid = secrets.compare_digest(
        credentials.username.encode(), USERNAME.encode()
    ) & secrets.compare_digest(credentials.password.encode(), PASSWORD.encode())
    if not valid:
        raise HTTPException(status_code=401, detail="Invalid username or password")
    token = secrets.token_urlsafe(32)
    sessions[token] = credentials.username
    response.set_cookie(COOKIE_NAME, token, httponly=True, samesite="lax")
    return {"username": credentials.username}


@router.post("/logout")
def logout(response: Response, session: str | None = Cookie(default=None)):
    sessions.pop(session, None)
    response.delete_cookie(COOKIE_NAME)
    return {}


@router.get("/me")
def me(username: str = Depends(current_user)):
    return {"username": username}
