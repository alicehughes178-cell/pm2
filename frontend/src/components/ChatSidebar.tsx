"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import type { BoardData } from "@/lib/kanban";

type Message = { role: "user" | "assistant"; content: string };

type ChatSidebarProps = {
  open: boolean;
  onBoard: (board: BoardData) => void;
  onSessionExpired: () => void;
  onClose: () => void;
};

export const ChatSidebar = ({ open, onBoard, onSessionExpired, onClose }: ChatSidebarProps) => {
  const [messages, setMessages] = useState<Message[]>([]);
  const [text, setText] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => {
    end.current?.scrollIntoView?.({ block: "end" });
  }, [messages, loading]);

  const send = async (event: FormEvent) => {
    event.preventDefault();
    const message = text.trim();
    if (!message || loading) {
      return;
    }
    const history = messages;
    setMessages([...history, { role: "user", content: message }]);
    setText("");
    setError(null);
    setLoading(true);
    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message, history }),
      });
      if (response.status === 401) {
        onSessionExpired();
        return;
      }
      if (!response.ok) {
        const body = await response.json().catch(() => null);
        throw new Error(
          typeof body?.detail === "string" ? body.detail : "The AI could not answer. Please try again."
        );
      }
      const data: { reply: string; board: BoardData } = await response.json();
      setMessages((current) => [...current, { role: "assistant", content: data.reply }]);
      onBoard(data.board);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not reach the server.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <aside
      aria-label="AI chat"
      hidden={!open}
      className="fixed inset-y-0 right-0 z-20 flex w-full max-w-[380px] flex-col border-l border-[var(--stroke)] bg-white shadow-[var(--shadow)]"
    >
      <div className="flex items-center justify-between border-b border-[var(--stroke)] px-5 py-4">
        <h2 className="font-display text-lg font-semibold text-[var(--navy)]">AI assistant</h2>
        <button
          type="button"
          onClick={onClose}
          className="rounded-full border border-[var(--stroke)] px-3 py-1 text-xs font-semibold uppercase tracking-wide text-[var(--navy)] transition hover:bg-[var(--surface)]"
        >
          Hide chat
        </button>
      </div>

      <div className="flex-1 space-y-3 overflow-y-auto px-5 py-4" aria-live="polite">
        {messages.length === 0 && (
          <p className="text-sm leading-6 text-[var(--navy-tint)]">
            Ask a question about your board, or ask for changes: add, edit, move or remove
            cards, or rename columns.
          </p>
        )}
        {messages.map((message, index) => (
          <div
            key={index}
            data-role={message.role}
            className={
              message.role === "user"
                ? "ml-8 whitespace-pre-wrap rounded-2xl bg-[var(--deep-teal)] px-4 py-3 text-sm text-white"
                : "mr-8 whitespace-pre-wrap rounded-2xl border border-[var(--stroke)] bg-[var(--surface)] px-4 py-3 text-sm text-[var(--navy)]"
            }
          >
            {message.content}
          </div>
        ))}
        {loading && <p className="text-sm text-[var(--navy-tint)]">Thinking...</p>}
        {error && (
          <p className="rounded-2xl border border-[var(--stroke)] px-4 py-3 text-sm font-medium text-[var(--navy)]">
            {error}
          </p>
        )}
        <div ref={end} />
      </div>

      <form onSubmit={send} className="flex gap-2 border-t border-[var(--stroke)] p-4">
        <input
          aria-label="Message"
          value={text}
          onChange={(event) => setText(event.target.value)}
          placeholder="Ask the assistant..."
          className="min-w-0 flex-1 rounded-xl border border-[var(--stroke)] px-3 py-2 text-sm text-[var(--navy)] outline-none focus:border-[var(--teal)]"
        />
        <button
          type="submit"
          disabled={loading || !text.trim()}
          className="rounded-xl bg-[var(--deep-teal)] px-4 py-2 text-sm font-semibold text-white transition hover:brightness-110 disabled:opacity-50"
        >
          Send
        </button>
      </form>
    </aside>
  );
};
