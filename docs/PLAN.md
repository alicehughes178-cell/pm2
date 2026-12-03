# Project plan

Status key: `[ ]` not started, `[x]` done. The agent ticks boxes as work completes. Stop for user approval where marked **APPROVAL GATE**.

## Decisions agreed with the user

- Model: `gpt-6.2-sol` (no `openai/` prefix) via the OpenAI API; `OPENAI_API_KEY` is read from `.env` in the project root.
- AI Kanban updates are returned as a list of operations (not a full board).
- Tests: pytest (backend), Vitest + Testing Library (frontend unit), Playwright (end to end). OpenAI client is mocked in automated tests, plus one real-call test that is skipped when no key is present.
- Scripts: `.ps1` (PowerShell) for PC, `.sh` for Mac and Linux, in `scripts/`.
- Database: SQLite file; schema documented as JSON in `docs/`.
- Backend serves the statically built frontend at `/` and the API under `/api`. Runs locally on port 8000.
- Python managed with `uv`. No Docker.
- Database schema (approved at the Part 5 gate): no `password_hash` column, no `created_at` / `updated_at` on cards, the seed includes the eight demo cards, and there are no migrations (delete the database file to reset).

## Design decisions made while building

Made by the agent and reported to the user in each part's summary; not separately approved. Say if any should change.

Backend

- Fake sign in: one hardcoded user (`user` / `password`). Sessions are an in-memory dict keyed by a random token held in an HTTP-only cookie, so a server restart signs everyone out. `current_user` (in `auth.py`) is the dependency that protects routes.
- SQLite through the standard library `sqlite3`, no ORM. One connection per request. `PRAGMA foreign_keys = ON` on every connection, because SQLite ignores foreign keys otherwise. The `PM_DB_PATH` environment variable overrides the database path (used by the end-to-end tests).
- Ids: columns and cards have text ids, unique across all boards, created by the browser (`createId`) or, for seed data, by the backend. Users and boards have integer ids. Reason: the frontend uses string ids, and columns and cards share one id namespace in the drag and drop code.
- A board is saved by replacing it whole in one transaction (all or nothing); positions are rewritten from array order. `PUT /api/board` returns the saved board.
- Validation: unique column ids; every card in exactly one column; each card's key equals its id; no id shared by a column and a card; card titles non-empty (422 otherwise). Column titles may be empty, because the UI lets a title be cleared while typing. An id already used by another board gives 409.
- Columns are not enforced as fixed on the server (a client could send any set). The UI only ever sends five.
- AI: the OpenAI Responses API (`client.responses.create`, and `responses.parse` for Structured Outputs in Part 9). The key is loaded with python-dotenv from the root `.env`; requests time out after 60 seconds. The 2+2 connectivity check is a command (`uv run python -m app.ai`), not an HTTP endpoint, so nothing unauthenticated can spend API credit.
- Chat (`POST /api/chat`): the model is given a system prompt containing the current board JSON, then the history (sent by the browser, never stored on the server), then the message, and must answer with `{ reply, operations }`. The operations are applied by plain code to a copy of the board. New cards get backend-generated ids. An operation with an unknown id or blank title is skipped and the others still apply; the user is told in the reply. The board is always returned. AI failures give 502 with a generic message, a missing key gives 503. No cap on history length (local MVP). The operation union is a plain union because Structured Outputs rejects the `oneOf` that a discriminated union produces.
- The test client uses `httpx2` (Starlette deprecated `httpx`). The frontend is mounted with `StaticFiles(check_dir=False)` so the app imports, and API tests run, before the frontend has been built.

Frontend

- Colour variables were renamed to match the scheme (`--accent-blue`, `--teal`, `--deep-teal`, `--navy`, `--navy-tint`, `--warm-grey`). Cards are white with Warm Grey borders; the scheme says Warm Grey for card backgrounds, so change this if you want grey cards.
- Card editing is inline. Edit and Remove sit in a row at the bottom of each card, and the new card form is wrapped in a card. A column with one card reads "1 card".
- Saving (`useBoard` hook): one save at a time, and only the newest board is kept while one is in flight, so typing never floods the server or arrives out of order. A failed save shows a message, the screen is not rolled back, and the next change retries (the whole board is sent each time). A 401 on load or save returns the user to sign in.
- Chat sidebar (`ChatSidebar`): the conversation lives in the component's state and is sent as `history` (the messages before the new one) with each request. It is lost on reload, not stored. The sidebar stays mounted when hidden, so hiding it does not lose the conversation. It is fixed to the right edge, 380px wide: on screens 1024px and wider it starts open and the board sits beside it; on narrower screens it starts hidden (it would cover the board) and opens over it. "Hide chat" and "Open chat" buttons toggle it. The reply's board replaces the board on screen (`replaceBoard` in `useBoard`) without a second save, because the server already saved it; any queued older save is dropped so it cannot overwrite the AI's change. A 401 returns the user to sign in. Server error messages (`detail`) are shown as the error. One message at a time: Send is disabled while waiting.
- Do not pass `disabled` to `useSortable`: it sets `aria-disabled` on the card and disables every control inside it. dnd-kit also gives each card `role="button"`, so tests match button names exactly.

Scripts and tooling

- Start scripts: run `uv sync`; build the frontend if `out/` is missing or older than the source (`npm ci` first if `node_modules` is missing); run the virtual environment's Python directly, so the saved PID is the server itself; poll `/api/hello` and fail with a message if the server exits or never answers. The `PORT` environment variable overrides port 8000. Redirect `start.ps1` output to a file instead of piping it: the server inherits the pipe and the caller hangs.
- End-to-end tests: their own server on port 8100 and database (`backend/data/e2e.db`), `workers: 1` (one user and one board are shared), never reuse an existing server, and each test resets the board through the API to a known fixture (`testBoard`). `PLAYWRIGHT_CHANNEL=msedge` runs them in installed Edge when Playwright's Chromium is not installed. The drag tests use a tall browser window so every card is on screen.

## Known limitations and unverified

- The `.sh` scripts are written but have not been run (developed on Windows).
- Persistence across a server restart is covered by a backend test and was checked by hand on the real app. It is not in the Playwright suite, which cannot restart its own server.
- Playwright's own Chromium could not be installed here (a download lock was held by another project's install), so the end-to-end tests have only been run in Edge.
- During the Part 6 live check, an older server unexpectedly answered on port 8000, and I could not find where it came from or reproduce it. If API routes give odd 404 or 405 responses, check what is listening on port 8000.
- `next dev` on port 3000 has no `/api`, so the app only works through the backend on port 8000.
- Chat and manual edits at the same moment: if the user edits the board while a chat request is in flight, the chat's board replaces the screen when it arrives, so that edit can be lost on screen (and an edit already saved before the chat ran is included, since the server reads the saved board). Not guarded, for simplicity.
- The chat sidebar was checked visually at 1500px and 480px wide only, and the real-model browser run was done once by hand (not part of the automated suite, which mocks the AI).

## Architecture overview

- `frontend/` Next.js, built with `output: "export"` to `frontend/out/`.
- `backend/app/`: `main.py` (app, startup hook, static mount), `auth.py`, `board.py`, `models.py`, `db.py`, `ai.py`. Tests in `backend/tests/`. The built frontend is served via `StaticFiles` mounted last at `/`, after the `/api` routes.
- `scripts/` `start.ps1`, `stop.ps1`, `start.sh`, `stop.sh`. Start builds the frontend if needed and runs uvicorn in the background; stop kills the process via a PID file.
- `docs/` plan, database documentation and `database-schema.json`.

API (as built):

- `GET /api/hello` (also the start script's readiness check)
- `POST /api/login`, `POST /api/logout`, `GET /api/me` (session cookie)
- `GET /api/board`, `PUT /api/board` (whole board, used by drag and drop and edits)
- `POST /api/chat` (message plus history in; the AI's operations are applied by the backend; `{ reply, board }` out, board always included)

---

## Part 1: Plan

Steps

- [x] Review AGENTS.md and the existing frontend code
- [x] Create `frontend/AGENTS.md` describing the existing code
- [x] Enrich this document with substeps, tests and success criteria for every part
- [x] User reviews and approves the plan **APPROVAL GATE**

Success criteria

- User has approved this document in writing.

---

## Part 2: Scaffolding

Steps

- [x] `uv init` the backend in `backend/`; add `fastapi`, `uvicorn`, `pytest`, `httpx2` (not `httpx`; Starlette deprecated it)
- [x] `backend/app/main.py`: FastAPI app with `GET /api/hello` returning JSON, and static example HTML served at `/` from `backend/app/static/` (the example page was replaced by the real frontend in Part 3; `/api/hello` stays as the start script's readiness check)
- [x] Write `scripts/start.ps1`, `scripts/stop.ps1`, `scripts/start.sh`, `scripts/stop.sh` (start runs server in background and writes a PID file; stop reads it and terminates the process)
- [x] Update `backend/AGENTS.md` and `scripts/AGENTS.md`; add `.env` loading note
- [x] Minimal root `README.md` with run instructions

Tests

- [x] pytest: `GET /api/hello` returns 200 and expected JSON; `GET /` returns 200 HTML containing the hello text

Success criteria

- `scripts/start.ps1` starts the server; browser at `http://localhost:8000/` shows the hello page, which calls `/api/hello` and displays the result; `scripts/stop.ps1` stops it cleanly. pytest passes.

---

## Part 3: Add in Frontend

Steps

- [x] Set `output: "export"` in `frontend/next.config.ts`; confirm `npm run build` produces `frontend/out/`
- [x] Replace the example HTML in the backend with `StaticFiles(directory=frontend/out, html=True)` mounted at `/` (after API routes)
- [x] Update start scripts to run `npm ci` / `npm run build` in `frontend/` when `out/` is missing or stale
- [x] Apply the project colour scheme from AGENTS.md to `globals.css` and components (replace yellow/blue/purple variables)
- [x] Add card editing (click to edit title and details), since this is a stated requirement and is missing from the demo
- [x] Update `frontend/AGENTS.md` to reflect changes

Tests

- [x] Vitest: existing tests still pass; new tests for card edit (save, cancel), rename column
- [x] Playwright (run against the backend, not the dev server; from Part 7 on, on its own port 8100 with its own database): board loads at `/`, add, edit, delete and drag a card
- [x] pytest: `GET /` serves the built index

Success criteria

- Kanban board displays at `http://localhost:8000/` using the colour scheme; all unit and e2e tests pass; the old hello page is gone (only the `/api/hello` endpoint remains).

---

## Part 4: Fake sign in

Steps

- [x] Backend: `POST /api/login` accepts `user` / `password`, sets an HTTP-only session cookie (random token kept in memory); `POST /api/logout` clears it; `GET /api/me` returns the user or 401
- [x] Frontend: login page shown at `/` when `GET /api/me` returns 401; login form with error message on bad credentials; Kanban shown when signed in; logout button in the header
- [x] Update docs and AGENTS.md files

Tests

- [x] pytest: correct credentials return 200 and a cookie; wrong credentials 401; `/api/me` with and without cookie; logout invalidates the session
- [x] Vitest: login form renders, submits, shows error on failure, board shown on success
- [x] Playwright: unauthenticated visit shows login; wrong password shows error; correct login shows board; logout returns to login; reload keeps session

Success criteria

- Board is not visible until signed in; sign in and sign out work end to end; tests pass.

---

## Part 5: Database modelling

Steps

- [x] Propose a schema supporting multiple users with one board per user. Approved version: `users` (id, username unique), `boards` (id, user_id unique, title), `columns` (id text, board_id, title, position), `cards` (id text, column_id, title, details, position). The original outline also had `password_hash` and `created_at` / `updated_at`; both were dropped (see Decisions)
- [x] Save the schema as JSON in `docs/database-schema.json` (tables, columns, types, keys, constraints, indexes)
- [x] Write `docs/DATABASE.md`: approach, how `position` ordering works, how the DB is created on first start, seed data for user `user`
- [x] **APPROVAL GATE:** user signs off on the schema before any backend DB code

Tests

- [x] None (design only); schema JSON must be valid JSON

Success criteria

- User has approved the schema and the documentation.

---

## Part 6: Backend API

Steps

- [x] SQLite access with the standard library `sqlite3` (no ORM); DB file at `backend/data/pm.db` (or `PM_DB_PATH`), created with tables and seed user and default board (5 columns, 8 demo cards) if missing
- [x] `GET /api/board` returns the signed-in user's board in the same shape the frontend uses (`columns` with `cardIds`, `cards` map)
- [x] `PUT /api/board` replaces the board state for the signed-in user (column titles, card contents and order) in one transaction; inconsistent payloads give 422, an id owned by another board gives 409
- [x] Endpoints require the session cookie; 401 otherwise
- [x] Update `backend/AGENTS.md`

Tests

- [x] pytest with a temporary DB per test: DB created when missing; seed data present; get board; rename column; add, edit, delete, move card persist; ordering preserved; two users do not see each other's boards; unauthenticated requests rejected; invalid payloads rejected with 422

Success criteria

- All backend tests pass; deleting the DB file and restarting recreates it with the default board.

---

## Part 7: Frontend + Backend

Steps

- [x] Frontend loads the board from `GET /api/board` after sign in; shows a loading state
- [x] Every change (rename, add, edit, delete, move) is saved through `PUT /api/board`; show a simple error message if a save fails
- [x] Remove `initialData` from runtime use (keep only as test fixture if needed)
- [x] Update `frontend/AGENTS.md`

Tests

- [x] Vitest: board loads from a mocked API; each change calls the API with the right payload; failed save shows an error
- [x] Playwright against the real backend on its own port and database: every change (add, edit, remove, rename while typing quickly, move between columns, reorder) survives a page reload and is checked on the server; changes survive logout and login; save failure message and recovery; session ending while editing
- [x] Server restart: not in Playwright (it cannot restart its own server). Covered by a backend test and checked by hand on the real app with the start and stop scripts
- [x] Full test run (`pytest`, `npm run test:unit`, `npm run test:e2e`) passes

Success criteria

- The board is persistent across reloads, sessions and restarts.

---

## Part 8: AI connectivity

Steps

- [x] Add `openai` and `python-dotenv` (the key is loaded from the root `.env`); module `backend/app/ai.py` with `ask(prompt)` calling `gpt-6.2-sol` through the Responses API
- [x] A script, not an HTTP endpoint, that asks "What is 2+2?" and prints the reply: `uv run python -m app.ai`
- [x] Clear error if `OPENAI_API_KEY` is missing or blank

Tests

- [x] pytest with mocked OpenAI client: function sends the right model and messages and returns the text
- [x] pytest real call, skipped when `OPENAI_API_KEY` is not set: "What is 2+2?" reply contains "4"
- [x] Manual check: run the real-call test once and report the output to the user (done: the model replied "4")

Success criteria

- A real call to `gpt-6.2-sol` succeeds and returns "4" (met). If the model name is rejected by the API, stop and ask the user rather than guessing another model.

---

## Part 9: Structured AI chat on the backend

Steps

- [x] `POST /api/chat` body: `{ message, history }`. Backend loads the user's board JSON and calls the AI with: system prompt, board JSON, history, and the user message
- [x] Structured Output schema (Pydantic): `{ reply: string, operations: Operation[] }` where operation is one of `create_card(column_id, title, details)`, `update_card(card_id, title?, details?)`, `move_card(card_id, column_id, position)`, `delete_card(card_id)`, `rename_column(column_id, title)`. Operations list may be empty
- [x] Backend validates and applies operations to the board in order, skipping (not rejecting) ones that reference unknown ids and telling the user in the reply, saves, and returns `{ reply, board }`; AI failures give 502, a missing key 503
- [x] Update `backend/AGENTS.md`

Tests

- [x] pytest (mocked AI): the prompt contains the board JSON, history and question; a reply with no operations leaves the board unchanged; each operation type is applied correctly; multiple operations in one reply apply in order; unknown ids handled without corrupting the board; malformed AI output returns a clear error; unauthenticated rejected
- [x] pytest real call (skipped without key): ask the AI to create a card and check the board changed

Success criteria

- Asking the AI to add, edit, move or delete cards changes the persisted board; plain questions return a reply with no board change; tests pass.

---

## Part 10: AI chat sidebar

Steps

- [x] Sidebar component in the frontend, using the colour scheme: message list, input, send button, loading indicator, error state; conversation history held in component state and sent with each request
- [x] Layout: board and sidebar side by side; sidebar collapsible so it works on smaller screens
- [x] When a chat response includes a changed board, update board state in the UI without a page reload
- [x] Update `frontend/AGENTS.md`, `README.md`

Tests

- [x] Vitest: sending a message shows it and the reply; loading and error states; board refreshes when the response contains a new board
- [x] Playwright with the AI call mocked at the network layer: chat message produces a reply and the board updates; plus one manual run against the real model, reported to the user
- [x] Full test run passes

Success criteria

- User can chat with the AI in the sidebar, and AI-driven card changes appear on the board immediately and persist after reload.
