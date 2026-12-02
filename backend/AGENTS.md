# Backend

FastAPI app managed with `uv` (Python 3.13). Dependencies are in `pyproject.toml`; dev dependencies are `pytest` and `httpx2` (used by FastAPI's `TestClient`).

## Layout

- `app/main.py` - FastAPI app. `GET /api/hello` returns JSON (also used by the start script as a readiness check). The built frontend (`../frontend/out`) is mounted at `/` last, so `/api` routes take precedence. `check_dir=False` lets the app import and API tests run before the frontend is built.
- `app/auth.py` - fake sign in. One hardcoded user (`user` / `password`). `POST /api/login` sets an HTTP-only `session` cookie holding a random token kept in an in-memory dict (lost on restart); `POST /api/logout` removes it; `GET /api/me` returns the user or 401. `current_user` is a FastAPI dependency for protecting routes (used from Part 6).
- `tests/` - pytest tests; `pythonpath = ["."]` in `pyproject.toml` lets tests import `app`. The test for `GET /` needs `frontend/out` to exist (run `npm run build` in `frontend/`, or start the app once with the script).

## Commands

Run from `backend/`:

- `uv run pytest` - run tests
- `uv run uvicorn app.main:app --port 8000` - run the server directly

Normally use the scripts in `scripts/` instead.
