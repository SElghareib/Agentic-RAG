"use client";

import { useEffect, useState } from "react";
import { Documents } from "@/components/Documents";
import { Chat } from "@/components/Chat";
import { ensureOrg, login, register, type Session } from "@/lib/api";

const STORAGE_KEY = "rag-session";

function loadSession(): Session | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? (JSON.parse(raw) as Session) : null;
  } catch {
    return null;
  }
}

export default function Home() {
  const [session, setSession] = useState<Session | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    setSession(loadSession());
    setReady(true);
  }, []);

  function save(s: Session | null) {
    setSession(s);
    try {
      if (s) localStorage.setItem(STORAGE_KEY, JSON.stringify(s));
      else localStorage.removeItem(STORAGE_KEY);
    } catch {
      /* storage unavailable: session lives in memory only */
    }
  }

  if (!ready) return null;
  if (!session) return <AuthForm onSession={save} />;

  return (
    <main style={{ maxWidth: 1100, margin: "0 auto", padding: 16 }}>
      <header style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <h1 style={{ fontSize: 20 }}>RAG Assistant</h1>
        <button onClick={() => save(null)}>Log out</button>
      </header>
      <div style={{ display: "grid", gridTemplateColumns: "minmax(280px, 1fr) 2fr", gap: 16 }}>
        <Documents session={session} onUnauthorized={() => save(null)} />
        <Chat session={session} />
      </div>
    </main>
  );
}

function AuthForm({ onSession }: { onSession: (s: Session) => void }) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      if (mode === "register") await register(email, password, fullName);
      const token = await login(email, password);
      const org = await ensureOrg(token);
      onSession({ token, orgId: org.id });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main style={{ maxWidth: 360, margin: "80px auto", padding: 16 }}>
      <h1 style={{ fontSize: 20 }}>{mode === "login" ? "Log in" : "Create account"}</h1>
      <form onSubmit={submit} style={{ display: "grid", gap: 8 }}>
        {mode === "register" && (
          <input placeholder="Full name (optional)" value={fullName} onChange={(e) => setFullName(e.target.value)} />
        )}
        <input type="email" required placeholder="Email" value={email} onChange={(e) => setEmail(e.target.value)} />
        <input
          type="password"
          required
          minLength={8}
          placeholder="Password (8+ characters)"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        <button disabled={busy}>{busy ? "…" : mode === "login" ? "Log in" : "Register"}</button>
      </form>
      {error && <p style={{ color: "#b00020" }}>{error}</p>}
      <p>
        <button type="button" onClick={() => setMode(mode === "login" ? "register" : "login")}>
          {mode === "login" ? "Need an account?" : "Have an account?"}
        </button>
      </p>
    </main>
  );
}
