"use client";

import { useEffect, useMemo, useState } from "react";
import {
  DndContext,
  DragOverlay,
  PointerSensor,
  useSensor,
  useSensors,
  closestCorners,
  type DragEndEvent,
  type DragStartEvent,
} from "@dnd-kit/core";
import { KanbanColumn } from "@/components/KanbanColumn";
import { KanbanCardPreview } from "@/components/KanbanCardPreview";
import { ChatSidebar } from "@/components/ChatSidebar";
import { createId, moveCard } from "@/lib/kanban";
import { useBoard } from "@/lib/useBoard";

type KanbanBoardProps = {
  onLogout: () => void;
};

export const KanbanBoard = ({ onLogout }: KanbanBoardProps) => {
  const { board, updateBoard, replaceBoard, loadFailed, saveFailed, sessionExpired } = useBoard();
  const [activeCardId, setActiveCardId] = useState<string | null>(null);
  // Open beside the board on wide screens; on narrow ones it would cover the board
  const [chatOpen, setChatOpen] = useState(
    () => window.matchMedia?.("(min-width: 1024px)").matches ?? true
  );

  const sensors = useSensors(
    useSensor(PointerSensor, {
      activationConstraint: { distance: 6 },
    })
  );

  const cardsById = useMemo(() => board?.cards ?? {}, [board]);

  useEffect(() => {
    if (sessionExpired) {
      onLogout();
    }
  }, [sessionExpired, onLogout]);

  const handleDragStart = (event: DragStartEvent) => {
    setActiveCardId(event.active.id as string);
  };

  const handleDragEnd = (event: DragEndEvent) => {
    const { active, over } = event;
    setActiveCardId(null);

    if (!over || active.id === over.id) {
      return;
    }

    updateBoard((prev) => ({
      ...prev,
      columns: moveCard(prev.columns, active.id as string, over.id as string),
    }));
  };

  const handleRenameColumn = (columnId: string, title: string) => {
    updateBoard((prev) => ({
      ...prev,
      columns: prev.columns.map((column) =>
        column.id === columnId ? { ...column, title } : column
      ),
    }));
  };

  const handleAddCard = (columnId: string, title: string, details: string) => {
    const id = createId("card");
    updateBoard((prev) => ({
      ...prev,
      cards: {
        ...prev.cards,
        [id]: { id, title, details: details || "No details yet." },
      },
      columns: prev.columns.map((column) =>
        column.id === columnId
          ? { ...column, cardIds: [...column.cardIds, id] }
          : column
      ),
    }));
  };

  const handleDeleteCard = (columnId: string, cardId: string) => {
    updateBoard((prev) => {
      return {
        ...prev,
        cards: Object.fromEntries(
          Object.entries(prev.cards).filter(([id]) => id !== cardId)
        ),
        columns: prev.columns.map((column) =>
          column.id === columnId
            ? {
                ...column,
                cardIds: column.cardIds.filter((id) => id !== cardId),
              }
            : column
        ),
      };
    });
  };

  const handleEditCard = (cardId: string, title: string, details: string) => {
    updateBoard((prev) => ({
      ...prev,
      cards: { ...prev.cards, [cardId]: { ...prev.cards[cardId], title, details } },
    }));
  };

  const activeCard = activeCardId ? cardsById[activeCardId] : null;

  if (loadFailed) {
    return (
      <div className="flex min-h-screen items-center justify-center px-6 text-center text-sm text-[var(--navy-tint)]">
        Could not load your board. Reload the page to try again.
      </div>
    );
  }

  if (!board) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-[var(--navy-tint)]">
        Loading your board...
      </div>
    );
  }

  return (
    <div className="relative overflow-hidden">
      <div className="pointer-events-none absolute left-0 top-0 h-[420px] w-[420px] -translate-x-1/3 -translate-y-1/3 rounded-full bg-[radial-gradient(circle,_rgba(101,176,183,0.25)_0%,_rgba(101,176,183,0.05)_55%,_transparent_70%)]" />
      <div className="pointer-events-none absolute bottom-0 right-0 h-[520px] w-[520px] translate-x-1/4 translate-y-1/4 rounded-full bg-[radial-gradient(circle,_rgba(2,143,157,0.18)_0%,_rgba(2,143,157,0.05)_55%,_transparent_75%)]" />

      <main
        className={`relative mx-auto flex min-h-screen max-w-[1500px] flex-col gap-10 px-6 pb-16 pt-12 ${
          chatOpen ? "lg:mr-[380px] lg:max-w-none" : ""
        }`}
      >
        <header className="flex flex-col gap-6 rounded-[32px] border border-[var(--stroke)] bg-white/80 p-8 shadow-[var(--shadow)] backdrop-blur">
          <div className="flex flex-wrap items-start justify-between gap-6">
            <div>
              <p className="text-xs font-semibold uppercase tracking-[0.35em] text-[var(--navy-tint)]">
                Single Board Kanban
              </p>
              <h1 className="mt-3 font-display text-4xl font-semibold text-[var(--navy)]">
                Kanban Studio
              </h1>
              <p className="mt-3 max-w-xl text-sm leading-6 text-[var(--navy-tint)]">
                Keep momentum visible. Rename columns, drag cards between stages,
                and capture quick notes without getting buried in settings.
              </p>
            </div>
            <div className="flex flex-col items-end gap-4">
              <div className="flex gap-2">
                {!chatOpen && (
                  <button
                    type="button"
                    onClick={() => setChatOpen(true)}
                    className="rounded-full border border-[var(--deep-teal)] px-4 py-2 text-xs font-semibold uppercase tracking-wide text-[var(--deep-teal)] transition hover:bg-[var(--surface)]"
                  >
                    Open chat
                  </button>
                )}
                <button
                  type="button"
                  onClick={onLogout}
                  className="rounded-full bg-[var(--deep-teal)] px-4 py-2 text-xs font-semibold uppercase tracking-wide text-white transition hover:brightness-110"
                >
                  Sign out
                </button>
              </div>
              <div className="rounded-2xl border border-[var(--stroke)] bg-[var(--surface)] px-5 py-4">
                <p className="text-xs font-semibold uppercase tracking-[0.25em] text-[var(--navy-tint)]">
                  Focus
                </p>
                <p className="mt-2 text-lg font-semibold text-[var(--teal)]">
                  One board. Five columns. Zero clutter.
                </p>
              </div>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-4">
            {board.columns.map((column) => (
              <div
                key={column.id}
                className="flex items-center gap-2 rounded-full border border-[var(--stroke)] px-4 py-2 text-xs font-semibold uppercase tracking-[0.2em] text-[var(--navy)]"
              >
                <span className="h-2 w-2 rounded-full bg-[var(--accent-blue)]" />
                {column.title}
              </div>
            ))}
          </div>
        </header>

        {saveFailed && (
          <p
            role="alert"
            className="-mt-4 rounded-2xl border border-[var(--stroke)] bg-white px-5 py-3 text-sm font-medium text-[var(--navy)]"
          >
            Your last change could not be saved. It will be tried again when you make another change.
          </p>
        )}

        <DndContext
          sensors={sensors}
          collisionDetection={closestCorners}
          onDragStart={handleDragStart}
          onDragEnd={handleDragEnd}
        >
          <section className="grid gap-6 lg:grid-cols-5">
            {board.columns.map((column) => (
              <KanbanColumn
                key={column.id}
                column={column}
                cards={column.cardIds.map((cardId) => board.cards[cardId])}
                onRename={handleRenameColumn}
                onAddCard={handleAddCard}
                onDeleteCard={handleDeleteCard}
                onEditCard={handleEditCard}
              />
            ))}
          </section>
          <DragOverlay>
            {activeCard ? (
              <div className="w-[260px]">
                <KanbanCardPreview card={activeCard} />
              </div>
            ) : null}
          </DragOverlay>
        </DndContext>
      </main>

      <ChatSidebar
        open={chatOpen}
        onBoard={replaceBoard}
        onSessionExpired={onLogout}
        onClose={() => setChatOpen(false)}
      />
    </div>
  );
};
