# Frontend

A standalone Next.js (App Router, TypeScript, Tailwind CSS v4) Kanban demo. It is a client-only prototype: board state lives in React state and is lost on reload. No backend calls, no auth.

## Stack

- Next.js 16.1.6, React 19.2.3
- Drag and drop: `@dnd-kit/core`, `@dnd-kit/sortable`, `@dnd-kit/utilities`
- Styling: Tailwind CSS v4 plus CSS variables in `src/app/globals.css`; `clsx` for conditional classes
- Fonts: Space Grotesk (display) and Manrope (body) via `next/font/google`
- Unit tests: Vitest, jsdom, Testing Library (config in `vitest.config.ts`, setup in `src/test/setup.ts`)
- End-to-end tests: Playwright (config in `playwright.config.ts`, specs in `tests/`)
- Path alias: `@/` maps to `src/`

## Layout

- `src/app/layout.tsx` - root layout, fonts, metadata (title "Kanban Studio")
- `src/app/page.tsx` - renders `<KanbanBoard />`
- `src/app/globals.css` - CSS variables (colours, shadow) and the `.font-display` class
- `src/lib/kanban.ts` - types (`Card`, `Column`, `BoardData`), `initialData` (5 columns, 8 cards), `moveCard` (pure function handling reorder within a column, move across columns, and drop on a column), `createId`
- `src/components/KanbanBoard.tsx` - client component; owns `BoardData` state and the dnd-kit `DndContext`; handlers for drag, rename column, add card, delete card; renders the header and a 5-column grid
- `src/components/KanbanColumn.tsx` - droppable column with editable title input, card count, sortable card list, empty state and `NewCardForm`
- `src/components/KanbanCard.tsx` - sortable card showing title, details and a Remove button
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
- `src/components/KanbanBoard.test.tsx` - renders 5 columns, renames a column, adds and removes a card
- `tests/kanban.spec.ts` - Playwright: board loads, add card, drag card between columns

Commands: `npm run test:unit`, `npm run test:e2e`, `npm run test:all`. Playwright starts `npm run dev` on 127.0.0.1:3000 unless it is already running.

## Known gaps against the project requirements

- Cards cannot be edited after creation (only added and removed)
- Colours in `globals.css` (`#ecad0a`, `#209dd7`, `#753991`, `#032147`, `#888888`) do not match the project colour scheme in the root AGENTS.md
- No persistence, sign in, or AI chat
- `next.config.ts` is empty (no static export yet)
