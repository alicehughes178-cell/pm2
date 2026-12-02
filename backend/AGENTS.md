# Backend

FastAPI app managed with `uv` (Python 3.13). Dependencies are in `pyproject.toml`; dev dependencies are `pytest` and `httpx2` (used by FastAPI's `TestClient`).

## Layout

- `app/main.py` - FastAPI app. `GET /api/hello` returns JSON. Static files in `app/static/` are mounted at `/` last, so `/api` routes take precedence. (Part 3 replaces `app/static/` with the built frontend.)
- `app/static/index.html` - temporary hello world page that calls `/api/hello`
- `tests/` - pytest tests; `pythonpath = ["."]` in `pyproject.toml` lets tests import `app`

## Commands

Run from `backend/`:

- `uv run pytest` - run tests
- `uv run uvicorn app.main:app --port 8000` - run the server directly

Normally use the scripts in `scripts/` instead.
