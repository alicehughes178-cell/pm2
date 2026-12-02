# Project plan

Status key: `[ ]` not started, `[x]` done. The agent ticks boxes as work completes. Stop for user approval where marked **APPROVAL GATE**.

## Decisions (agreed with user)

- Model: `gpt-6.2-sol` via the OpenAI API; `OPENAI_API_KEY` is read from `.env` in the project root.
- AI Kanban updates are returned as a list of operations (not a full board).
- Tests: pytest (backend), Vitest + Testing Library (frontend unit), Playwright (end to end). OpenAI client is mocked in automated tests, plus one real-call test that is skipped when no key is present.
- Scripts: `.ps1` (PowerShell) for PC, `.sh` for Mac and Linux, in `scripts/`.
- Database: SQLite file; schema documented as JSON in `docs/`.
- Backend serves the statically built frontend at `/` and the API under `/api`. Runs locally on port 8000.
- Python managed with `uv`. No Docker.

## Architecture overview

- `frontend/` Next.js, built with `output: "export"` to `frontend/out/`.
- `backend/` FastAPI app (`backend/app/`), tests in `backend/tests/`. Serves `frontend/out/` via `StaticFiles` mounted last at `/`, after the `/api` routes.
- `scripts/` `start.ps1`, `stop.ps1`, `start.sh`, `stop.sh`. Start builds the frontend if needed and runs `uv run uvicorn`; stop kills the process via a PID file.
- `docs/` plan and database documentation.

Proposed API (final shape confirmed in Parts 4 and 6):

- `POST /api/login`, `POST /api/logout`, `GET /api/me` (session cookie)
- `GET /api/board`, `PUT /api/board` (whole board, used by drag and drop and edits)
- `POST /api/chat` (message plus history in, reply plus optional operations out; backend applies operations and returns the updated board)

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

- [x] `uv init` the backend in `backend/`; add `fastapi`, `uvicorn`, `pytest`, `httpx`
- [x] `backend/app/main.py`: FastAPI app with `GET /api/hello` returning JSON, and static example HTML served at `/` from `backend/app/static/`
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
- [x] Playwright (run against the backend at port 8000, not the dev server): board loads at `/`, add, edit, delete and drag a card
- [x] pytest: `GET /` serves the built index

Success criteria

- Kanban board displays at `http://localhost:8000/` using the colour scheme; all unit and e2e tests pass; no references to the old hello page remain.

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

- [ ] Propose a schema supporting multiple users with one board per user: tables `users` (id, username, password_hash placeholder), `boards` (id, user_id unique, title), `columns` (id, board_id, title, position), `cards` (id, column_id, title, details, position, created_at, updated_at)
- [ ] Save the schema as JSON in `docs/database-schema.json` (tables, columns, types, keys, constraints, indexes)
- [ ] Write `docs/DATABASE.md`: approach, how `position` ordering works, how the DB is created on first start, seed data for user `user`
- [ ] **APPROVAL GATE:** user signs off on the schema before any backend DB code

Tests

- [ ] None (design only); schema JSON must be valid JSON

Success criteria

- User has approved the schema and the documentation.

---

## Part 6: Backend API

Steps

- [ ] SQLite access with the standard library `sqlite3` (no ORM); DB file at `backend/data/pm.db`, created with tables and seed user and default board (5 columns) if missing
- [ ] `GET /api/board` returns the signed-in user's board in the same shape the frontend uses (`columns` with `cardIds`, `cards` map)
- [ ] `PUT /api/board` replaces the board state for the signed-in user (columns titles, card contents and order)
- [ ] Endpoints require the session cookie; 401 otherwise
- [ ] Update `backend/AGENTS.md`

Tests

- [ ] pytest with a temporary DB per test: DB created when missing; seed data present; get board; rename column; add, edit, delete, move card persist; ordering preserved; two users do not see each other's boards; unauthenticated requests rejected; invalid payloads rejected with 422

Success criteria

- All backend tests pass; deleting the DB file and restarting recreates it with the default board.

---

## Part 7: Frontend + Backend

Steps

- [ ] Frontend loads the board from `GET /api/board` after sign in; shows a loading state
- [ ] Every change (rename, add, edit, delete, move) is saved through `PUT /api/board`; show a simple error message if a save fails
- [ ] Remove `initialData` from runtime use (keep only as test fixture if needed)
- [ ] Update `frontend/AGENTS.md`

Tests

- [ ] Vitest: board loads from a mocked API; each change calls the API with the right payload; failed save shows an error
- [ ] Playwright against the real backend with a fresh DB: changes survive a page reload; changes survive logout and login; changes survive a server restart
- [ ] Full test run (`pytest`, `npm run test:unit`, `npm run test:e2e`) passes

Success criteria

- The board is persistent across reloads, sessions and restarts.

---

## Part 8: AI connectivity

Steps

- [ ] Add `openai` and `python-dotenv` (or load `.env` via uvicorn `--env-file`); module `backend/app/ai.py` with one function calling `gpt-6.2-sol` through the OpenAI client
- [ ] Temporary endpoint or script that asks "What is 2+2?" and returns the reply
- [ ] Clear error if `OPENAI_API_KEY` is missing

Tests

- [ ] pytest with mocked OpenAI client: function sends the right model and messages and returns the text
- [ ] pytest real call, skipped when `OPENAI_API_KEY` is not set: "What is 2+2?" reply contains "4"
- [ ] Manual check: run the real-call test once and report the output to the user

Success criteria

- A real call to `gpt-6.2-sol` succeeds and returns "4". If the model name is rejected by the API, stop and ask the user rather than guessing another model.

---

## Part 9: Structured AI chat on the backend

Steps

- [ ] `POST /api/chat` body: `{ message, history }`. Backend loads the user's board JSON and calls the AI with: system prompt, board JSON, history, and the user message
- [ ] Structured Output schema (Pydantic): `{ reply: string, operations: Operation[] }` where operation is one of `create_card(column_id, title, details)`, `update_card(card_id, title?, details?)`, `move_card(card_id, column_id, position)`, `delete_card(card_id)`, `rename_column(column_id, title)`. Operations list may be empty
- [ ] Backend validates and applies operations to the board in order, skipping or rejecting ones that reference unknown ids, saves, and returns `{ reply, board }`
- [ ] Update `backend/AGENTS.md`

Tests

- [ ] pytest (mocked AI): the prompt contains the board JSON, history and question; a reply with no operations leaves the board unchanged; each operation type is applied correctly; multiple operations in one reply apply in order; unknown ids handled without corrupting the board; malformed AI output returns a clear error; unauthenticated rejected
- [ ] pytest real call (skipped without key): ask the AI to create a card and check the board changed

Success criteria

- Asking the AI to add, edit, move or delete cards changes the persisted board; plain questions return a reply with no board change; tests pass.

---

## Part 10: AI chat sidebar

Steps

- [ ] Sidebar component in the frontend, using the colour scheme: message list, input, send button, loading indicator, error state; conversation history held in component state and sent with each request
- [ ] Layout: board and sidebar side by side; sidebar collapsible so it works on smaller screens
- [ ] When a chat response includes a changed board, update board state in the UI without a page reload
- [ ] Update `frontend/AGENTS.md`, `README.md`

Tests

- [ ] Vitest: sending a message shows it and the reply; loading and error states; board refreshes when the response contains a new board
- [ ] Playwright with the AI call mocked at the network layer: chat message produces a reply and the board updates; plus one manual run against the real model, reported to the user
- [ ] Full test run passes

Success criteria

- User can chat with the AI in the sidebar, and AI-driven card changes appear on the board immediately and persist after reload.
