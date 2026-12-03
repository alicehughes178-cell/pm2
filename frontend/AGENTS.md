# Frontend

Next.js (App Router, TypeScript, Tailwind CSS v4) Kanban board, built as a static export (`output: "export"` in `next.config.ts`) into `out/`, which the FastAPI backend serves at `/`. The board is loaded from `GET /api/board` and every change is saved with `PUT /api/board`, so it persists across reloads, sign ins and server restarts. The other backend calls are the sign in endpoints.

## Stack

- Next.js 16.1.6, React 19.2.3
- Drag and drop: `@dnd-kit/core`, `@dnd-kit/sortable`, `@dnd-kit/utilities`
- Styling: Tailwind CSS v4 plus CSS variables in `src/app/globals.css` (project colour scheme: `--accent-blue`, `--teal`, `--deep-teal`, `--navy`, `--navy-tint`, `--warm-grey`); `clsx` for conditional classes
- Fonts: Space Grotesk (display) and Manrope (body) via `next/font/google`
- Unit tests: Vitest, jsdom, Testing Library (config in `vitest.config.ts`, setup in `src/test/setup.ts`)
- End-to-end tests: Playwright (config in `playwright.config.ts`, specs in `tests/`)
- Path alias: `@/` maps to `src/`

## Layout

- `src/app/layout.tsx` - root layout, fonts, metadata (title "Kanban Studio")
- `src/app/page.tsx` - renders `<AuthGate />`
- `src/app/globals.css` - CSS variables (colours, shadow) and the `.font-display` class
- `src/components/AuthGate.tsx` - client component; calls `GET /api/me` on load and shows a loading state, `LoginForm` (401) or `KanbanBoard` (200); handles sign out via `POST /api/logout`
- `src/components/LoginForm.tsx` - username and password form posting to `/api/login`; shows "Invalid username or password" on failure
- `src/lib/kanban.ts` - types (`Card`, `Column`, `BoardData`), `moveCard` (pure function handling reorder within a column, move across columns, and drop on a column), `createId`
- `src/lib/useBoard.ts` - hook that loads the board and saves changes. `updateBoard(change)` applies a change and queues a save. Saves go one at a time and only the newest board is kept while one is in flight, so typing in a column title does not flood the server or arrive out of order. Exposes `loadFailed`, `saveFailed` (shown as a message; the next change retries because the whole board is sent each time) and `sessionExpired` (a 401, which returns the user to sign in). `replaceBoard(board)` shows a board the server has already saved (a chat reply) without saving it again, and drops any queued older save
- `src/components/KanbanBoard.tsx` - client component taking an `onLogout` prop (Sign out button in the header); uses `useBoard` and the dnd-kit `DndContext`; shows loading, load-error and save-error states; handlers for drag, rename column, add card, edit card, delete card; renders the header and a 5-column grid
- `src/components/ChatSidebar.tsx` - AI chat in a fixed right-hand panel (380px). Takes `open`, `onBoard`, `onSessionExpired`, `onClose`. Keeps the messages in state and posts `{ message, history }` to `POST /api/chat`; shows a "Thinking..." indicator, the server's error text (or a general one), and disables Send while waiting. The reply's board goes to `onBoard`. It stays mounted when hidden (`hidden` attribute) so the conversation is kept
- `src/components/KanbanColumn.tsx` - droppable column with editable title input, card count, sortable card list, empty state and `NewCardForm`
- `src/components/KanbanCard.tsx` - sortable card showing title, details, Edit and Remove buttons; Edit swaps the card for an inline form (Save / Cancel). Drag listeners are removed while editing. Do not pass `disabled` to `useSortable` here: it sets `aria-disabled` on the card, which disables every control inside it
- `src/components/KanbanCardPreview.tsx` - card visual used inside `DragOverlay`
- `src/components/NewCardForm.tsx` - collapsible form to add a card (title required, details optional)

## Data model

```ts
Card   = { id, title, details }
Column = { id, title, cardIds: string[] }
BoardData = { columns: Column[], cards: Record<string, Card> }
```

Column order and card order within a column are both array order. Card ids look like `card-1`; new ids come from `createId`.

## Tests

- `src/lib/kanban.test.ts` - `moveCard` unit tests
- `src/components/KanbanBoard.test.tsx` - with `fetch` mocked: loading, board comes from the API, load failure, expired session; each change (rename, add, edit, remove) sends the right board; cancel and empty title send nothing; failed save shows a message and the next success clears it; saves are one at a time with the newest last; singular card label. dnd-kit gives each card `role="button"`, so query Save/Cancel by exact name (`{ name: "Save" }`), not a regex
- `src/components/ChatSidebar.test.tsx` - rendered inside `KanbanBoard` with `fetch` mocked: message and reply shown, loading state, no empty sends, history sent with each message, server and network errors, 401 returns to sign in, a returned board replaces the screen without a save and later edits build on it, hide and reopen keeps the conversation
- `src/components/AuthGate.test.tsx` - loading, login form, existing session, failed session check, successful and failed login, sign out (fetch mocked)
- `src/test/fixtures.ts` - `testBoard`, the demo board with fixed ids (also used by the e2e tests to reset the board); `src/test/mockApi.ts` - fake `fetch` keyed by "METHOD /url"
- `tests/auth.spec.ts` - Playwright: login form when signed out, wrong credentials, sign in, session survives reload, sign out, changes survive sign out and sign in
- `tests/chat.spec.ts` - Playwright with `/api/chat` mocked via `page.route`. The mock saves the board change through the real API first (as the real endpoint does), so the reload checks are meaningful: reply shown, AI change appears and persists, history sent, failure message, hide and show, layout on wide and narrow screens. The real model is not in the automated suite (manual run only)
- `tests/kanban.spec.ts` - Playwright: each change (add, edit, remove, rename while typing quickly, move between columns, reorder within a column) is checked on the server and again after a reload; save failure message and recovery; session ending while editing. `tests/helpers.ts` has `login` (through the form), `signInWithKnownBoard` (through the API, resets the board to `testBoard`), `savedBoard`, and `removeButton` (match the exact name: the card itself has `role="button"`)

Commands: `npm run test:unit`, `npm run test:e2e`, `npm run test:all`. `test:e2e` rebuilds `out/`, then Playwright starts its own FastAPI server on port 8100 with a separate database (`backend/data/e2e.db`, via `PM_DB_PATH`), so it never touches the app on port 8000 or its data, and never reuses a stale server. Tests run one at a time (`workers: 1`) because they share one user and one board. The browser window is made tall in `kanban.spec.ts` so every card is on screen for dragging. Set `PLAYWRIGHT_CHANNEL=msedge` to use installed Edge when Playwright's Chromium is not installed. Server restarts are covered by the backend tests, not Playwright.

## Known gaps against the project requirements

- If the user edits the board while a chat request is in flight, the chat's board replaces the screen when it arrives
- `next dev` on port 3000 has no `/api`, so sign in only works through the backend on port 8000

Note: Next.js adds its own empty `role="alert"` element, so in Playwright match the login error by text, not `getByRole("alert")`. `tsconfig.json` has `"types": ["vitest/globals"]` so `tsc` accepts test globals.
