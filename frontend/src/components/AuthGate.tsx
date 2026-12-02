"use client";

import { useEffect, useState } from "react";
import { KanbanBoard } from "@/components/KanbanBoard";
import { LoginForm } from "@/components/LoginForm";

type Status = "loading" | "signedOut" | "signedIn";

export const AuthGate = () => {
  const [status, setStatus] = useState<Status>("loading");

  useEffect(() => {
    fetch("/api/me")
      .then((response) => setStatus(response.ok ? "signedIn" : "signedOut"))
      .catch(() => setStatus("signedOut"));
  }, []);

  const handleLogout = async () => {
    await fetch("/api/logout", { method: "POST" });
    setStatus("signedOut");
  };

  if (status === "loading") {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-[var(--navy-tint)]">
        Loading...
      </div>
    );
  }

  if (status === "signedOut") {
    return <LoginForm onLogin={() => setStatus("signedIn")} />;
  }

  return <KanbanBoard onLogout={handleLogout} />;
};
