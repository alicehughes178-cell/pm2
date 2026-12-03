import { useEffect, useRef, useState } from "react";
import type { BoardData } from "@/lib/kanban";

/**
 * Loads the signed-in user's board and saves every change to the backend.
 *
 * Saves are sent one at a time, and while one is in flight only the newest
 * board is kept for the next one. So rapid changes (typing in a column title)
 * produce few requests, and they can never arrive out of order.
 */
export const useBoard = () => {
  const [board, setBoard] = useState<BoardData | null>(null);
  const [loadFailed, setLoadFailed] = useState(false);
  const [saveFailed, setSaveFailed] = useState(false);
  const [sessionExpired, setSessionExpired] = useState(false);

  const latest = useRef<BoardData | null>(null);
  const pending = useRef<BoardData | null>(null);
  const saving = useRef(false);

  useEffect(() => {
    fetch("/api/board")
      .then(async (response) => {
        if (response.status === 401) {
          setSessionExpired(true);
          return;
        }
        if (!response.ok) {
          throw new Error("Load failed");
        }
        const data: BoardData = await response.json();
        latest.current = data;
        setBoard(data);
      })
      .catch(() => setLoadFailed(true));
  }, []);

  const flush = async () => {
    if (saving.current) {
      return;
    }
    saving.current = true;
    while (pending.current) {
      const next = pending.current;
      pending.current = null;
      try {
        const response = await fetch("/api/board", {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(next),
        });
        if (response.status === 401) {
          setSessionExpired(true);
        }
        setSaveFailed(!response.ok);
      } catch {
        setSaveFailed(true);
      }
    }
    saving.current = false;
  };

  const updateBoard = (change: (current: BoardData) => BoardData) => {
    if (!latest.current) {
      return;
    }
    const next = change(latest.current);
    latest.current = next;
    setBoard(next);
    pending.current = next;
    void flush();
  };

  // For a board the server has already saved (a chat reply): show it without saving
  // it again, and drop any queued older save that would overwrite it.
  const replaceBoard = (next: BoardData) => {
    latest.current = next;
    pending.current = null;
    setBoard(next);
  };

  return { board, updateBoard, replaceBoard, loadFailed, saveFailed, sessionExpired };
};
