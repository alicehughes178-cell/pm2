# Frontend

Next.js (App Router, TypeScript, Tailwind CSS v4) Kanban board, built as a static export (`output: "export"` in `next.config.ts`) into `out/`, which the FastAPI backend serves at `/`. Board state currently lives in React state and is lost on reload. No backend calls, no auth yet.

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
- `src/app/page.tsx` - renders `<KanbanBoard />`
- `src/app/globals.css` - CSS variables (colours, shadow) and the `.font-display` class
- `src/lib/kanban.ts` - types (`Card`, `Column`, `BoardData`), `initialData` (5 columns, 8 cards), `moveCard` (pure function handling reorder within a column, move across columns, and drop on a column), `createId`
- `src/components/KanbanBoard.tsx` - client component; owns `BoardData` state and the dnd-kit `DndContext`; handlers for drag, rename column, add card, edit card, delete card; renders the header and a 5-column grid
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
- `src/components/KanbanBoard.test.tsx` - renders 5 columns, renames a column, adds and removes a card, edits a card (save, cancel, empty title rejected). dnd-kit gives each card `role="button"`, so query Save/Cancel by exact name (`{ name: "Save" }`), not a regex
- `tests/kanban.spec.ts` - Playwright: board loads, add card, drag card between columns, edit card, rename column

Commands: `npm run test:unit`, `npm run test:e2e`, `npm run test:all`. `test:e2e` rebuilds `out/` first, then Playwright starts the FastAPI server (`uv run uvicorn` in `../backend`, port 8000) unless one is already running, so port 8000 must be free or hold this app. Set `PLAYWRIGHT_CHANNEL=msedge` to use installed Edge when Playwright's Chromium is not installed.

## Known gaps against the project requirements

- No persistence, sign in, or AI chat yet (Parts 4 to 10)
- Column header says "1 cards" for a single card (pre-existing)
