# Backend

FastAPI app managed with `uv` (Python 3.13). Dependencies are in `pyproject.toml`; dev dependencies are `pytest` and `httpx2` (used by FastAPI's `TestClient`).

## Layout

- `app/main.py` - FastAPI app. `GET /api/hello` returns JSON (also used by the start script as a readiness check). The built frontend (`../frontend/out`) is mounted at `/` last, so `/api` routes take precedence. `check_dir=False` lets the app import and API tests run before the frontend is built.
- `app/auth.py` - fake sign in. One hardcoded user (`user` / `password`). `POST /api/login` sets an HTTP-only `session` cookie holding a random token kept in an in-memory dict (lost on restart); `POST /api/logout` removes it; `GET /api/me` returns the user or 401. `current_user` is a FastAPI dependency for protecting routes (used from Part 6).
- `app/models.py` - Pydantic `Board`, `Column`, `Card` (the same JSON shape the frontend uses: `columns` with `cardIds`, and a `cards` map). `Board` validates consistency: unique column ids, every card in exactly one column, card keys match ids, no id shared by a column and a card. Card titles must be non-empty; column titles may be empty (the UI lets a title be cleared while typing).
- `app/db.py` - SQLite access (standard library `sqlite3`, no ORM). `DB_PATH` is `backend/data/pm.db` (git-ignored), or the file named by the `PM_DB_PATH` environment variable (used by the end-to-end tests). `init_db()` runs on app start: creates the folder, file and tables if missing, and seeds user `user` with the five columns and eight demo cards if there are no users. `get_board` / `save_board` read and replace a board; `save_board` is one transaction (all or nothing). Every connection turns on `PRAGMA foreign_keys`. The `SCHEMA` text mirrors `docs/database-schema.json`, and a test fails if they drift apart.
- `app/board.py` - `GET /api/board` and `PUT /api/board` for the signed-in user (401 without a session). PUT takes the whole board, replaces the stored one and returns it; an id already used by another board gives 409; an inconsistent payload gives 422.
- `app/ai.py` - OpenAI access. `MODEL = "gpt-6.2-sol"`. `get_client()` raises a clear error if `OPENAI_API_KEY` is missing or blank; the key is loaded from `.env` in the project root (git-ignored) with python-dotenv. `ask(prompt)` sends one prompt through the Responses API (`client.responses.create`) and returns `output_text`. `uv run python -m app.ai` asks "What is 2+2?" as a manual connectivity check. There is deliberately no HTTP endpoint for this. Part 9 will add `/api/chat`, using `client.responses.parse` for Structured Outputs.
- `tests/` - pytest tests; `test_ai.py` uses a fake client, plus one real call to the model that is skipped when `OPENAI_API_KEY` is not set (it costs a request and needs network). `conftest.py` points `db.DB_PATH` at a temporary file per test and provides `client` (app started, database seeded) and `signed_in` fixtures; `pythonpath = ["."]` in `pyproject.toml` lets tests import `app`. To reset the data, stop the server and delete `backend/data/pm.db`. The test for `GET /` needs `frontend/out` to exist (run `npm run build` in `frontend/`, or start the app once with the script).

## Commands

Run from `backend/`:

- `uv run pytest` - run tests
- `uv run uvicorn app.main:app --port 8000` - run the server directly

Normally use the scripts in `scripts/` instead.
