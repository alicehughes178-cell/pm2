# Database

SQLite, one file at `backend/data/pm.db`, accessed with the standard library `sqlite3` (no ORM). The full structure is in [database-schema.json](database-schema.json), which is the source of truth; this page explains the choices.

## Tables

| Table | Purpose | Key columns |
|---|---|---|
| `users` | One row per user | `id`, `username` (unique) |
| `boards` | A user's board | `id`, `user_id` (unique, FK), `title` |
| `columns` | Columns of a board | `id` (text), `board_id` (FK), `title`, `position` |
| `cards` | Cards in a column | `id` (text), `column_id` (FK), `title`, `details`, `position` |

Relationships: user has one board, a board has many columns, a column has many cards. All foreign keys use `ON DELETE CASCADE`, so deleting a user removes their board, columns and cards. SQLite ignores foreign keys unless `PRAGMA foreign_keys = ON` is run on each connection, so the backend must do this every time it connects.

## Ids

- `users.id` and `boards.id` are auto-incrementing integers. They never appear in the frontend.
- `columns.id` and `cards.id` are text ids such as `col-3f9a2b1c` and `card-k2j4h1x9`, unique across all boards. The frontend already works with string ids, creates new card ids in the browser, and shares one id namespace between columns and cards in its drag and drop code. Integer ids from two tables would collide there. The AI will also refer to cards and columns by these ids.

## Ordering

Columns are ordered by `position` within a board, and cards by `position` within a column. Positions are 0-based and contiguous (0, 1, 2, ...). They are not unique-constrained, because reordering would break a unique constraint part-way through an update. Instead, whenever a board is saved, positions are rewritten from the order of the incoming arrays. Reads use `ORDER BY position`.

## How the board is saved

The frontend sends the whole board and the backend replaces the stored one in a single transaction: delete the board's columns (cards go with them by cascade), then insert the columns and cards from the payload with fresh positions. This is the simplest approach and is cheap at this scale. AI changes use the same path: the backend loads the board, applies the AI's operations in memory, then saves it.

Reading builds the shape the frontend already uses:

```json
{
  "columns": [{ "id": "col-3f9a2b1c", "title": "Backlog", "cardIds": ["card-k2j4h1x9"] }],
  "cards": { "card-k2j4h1x9": { "id": "card-k2j4h1x9", "title": "...", "details": "..." } }
}
```

## Creation and seeding

On backend start, if `backend/data/pm.db` does not exist it is created (the `data/` folder too), the tables and indexes are created, and the pragma is applied. If the `users` table is empty, the seed is applied: user `user`, a board titled "My Board", the five columns (Backlog, Discovery, In Progress, Review, Done) and the eight demo cards from the current frontend, so a fresh install looks like the demo. To reset, stop the server and delete the file. `backend/data/` is git-ignored. The `PM_DB_PATH` environment variable points the backend at a different file (the end-to-end tests use `backend/data/e2e.db`).

## What is not stored

- Passwords. The MVP sign in is hardcoded (`user` / `password`) in the backend. The session's username is matched to the `users` row.
- Sessions. They stay in memory, so a server restart signs everyone out.
- AI chat history. The frontend keeps the conversation and sends it with each request.

## Changing the schema

There are no migrations in the MVP. While developing, change the schema and delete the database file. If real data ever needs preserving, add a version number and migrations then.

## Differences from the outline in PLAN.md

- No `password_hash` column on `users`: nothing would read it yet, and the sign in is hardcoded. Adding it later is one column.
- No `created_at` / `updated_at` on `cards`: no requirement uses them, and replacing the whole board on each save would reset them anyway.
- Seed includes the demo cards, not only empty columns.
