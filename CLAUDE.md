# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

A Project Management MVP: a Kanban board with an AI chat sidebar that can create/edit/move/delete cards and rename columns. FastAPI backend serves a statically-exported Next.js frontend. Single hardcoded user (`user` / `password`), one board per user, runs locally. Full requirements and decisions are in `AGENTS.md` (root); detailed per-area notes live in `backend/AGENTS.md`, `frontend/AGENTS.md`, and `scripts/AGENTS.md` — **read the relevant one before editing that area**, since they document file-by-file behavior, edge cases, and test gotchas that would otherwise take several files to piece together. Keep those AGENTS.md files up to date when you change behavior they describe.

`docs/PLAN.md` is the working plan; `docs/DATABASE.md` and `docs/database-schema.json` are the DB source of truth.

## Commands

Run the app: `scripts/start.ps1` (Windows) or `scripts/start.sh` (Mac/Linux), stop with the matching `stop` script. First run builds the frontend; then open http://localhost:8000. Needs `OPENAI_API_KEY` in root `.env` for the AI chat.

Backend (from `backend/`):
- `uv run pytest` — run all tests
- `uv run pytest tests/test_chat.py::test_name` — run a single test
- `uv run uvicorn app.main:app --port 8000` — run server directly (prefer the scripts)
- Tests involving the real model are skipped automatically when `OPENAI_API_KEY` is unset; they cost real requests when it is set.

Frontend (from `frontend/`):
- `npm run test:unit` — Vitest unit tests
- `npm run test:e2e` — Playwright, rebuilds `out/` first, runs its own server on port 8100 against its own DB (`backend/data/e2e.db`); set `PLAYWRIGHT_CHANNEL=msedge` if Chromium isn't installed
- `npm run test:all` — unit then e2e
- `npm run lint` / `npm run build`

## Architecture

- **Data flow**: the frontend holds no source of truth — it loads the board via `GET /api/board` and saves the *entire* board via `PUT /api/board` on every change (rename, add, edit, move, delete). The backend replaces the stored board in one transaction. AI chat changes go through the same save path after applying operations in memory.
- **Board shape** (shared by frontend types and backend Pydantic models): `{ columns: [{ id, title, cardIds }], cards: { [id]: { id, title, details } } }`. Column/card order is array order; ids are strings (`col-...`, `card-...`), sharing one namespace, because dnd-kit needs that.
- **AI chat** (`backend/app/ai.py`, `backend/app/chat.py`): uses OpenAI's Responses API with Structured Outputs (`ask_structured`) to get a typed `AIResponse { reply, operations }`. Operations are a plain (non-discriminated) union — Structured Outputs rejects discriminated unions. Operations apply to an in-memory copy of the board; invalid ones (bad id, blank title) are skipped and reported in the reply text, not raised as errors. Chat history is kept client-side only, never persisted.
- **Auth**: trivial by design — one hardcoded credential pair, session token in an in-memory dict (not the DB), lost on server restart. Don't over-engineer this for the MVP.
- **DB**: raw `sqlite3`, no ORM, no migrations (edit schema + delete the db file during development). Saving a board is delete-then-reinsert-with-fresh-positions, not a diff — this is intentional for simplicity at this scale.
- **Static serving**: the backend mounts `frontend/out` at `/` *after* registering `/api` routes, so API routes always take precedence.

## Coding standards (from root AGENTS.md)

- Keep it simple — no over-engineering, no unneeded defensive programming, no speculative features.
- Be concise; no emojis, ever.
- When debugging, find the root cause with evidence before fixing — don't guess.
- Use current, idiomatic versions of libraries (Next.js 16, React 19, Pydantic/FastAPI as pinned in `pyproject.toml`).
