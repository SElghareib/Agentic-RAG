"use client";

import Link from "next/link";

import { useCallback, useEffect, useState } from "react";
import { Chat } from "@/components/Chat";
import { Documents } from "@/components/Documents";
import { ensureOrg, login, register, type Session } from "@/lib/api";

const STORAGE_KEY = "rag-session";

function loadSession(): Session | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<Session>;
    return typeof parsed.token === "string" && typeof parsed.orgId === "string"
      ? { token: parsed.token, orgId: parsed.orgId }
      : null;
  } catch {
    return null;
  }
}

function Brand({ compact = false }: { compact?: boolean }) {
  return (
    <div className={`rag-brand ${compact ? "compact" : ""}`}>
      <span className="rag-brand-mark" aria-hidden="true"><svg viewBox="0 0 32 32"><path d="M16 3.5 26 7v8.2c0 6.1-4.1 10.4-10 13.3C10.1 25.6 6 21.3 6 15.2V7l10-3.5Z" /><path d="m11.5 15.8 3 3 6.2-6.4" /></svg></span>
      <span className="rag-brand-copy"><strong>ARCHIVE<span> / </span>RAG</strong><small>KNOWLEDGE INTELLIGENCE</small></span>
    </div>
  );
}

function AuthForm({ onSession }: { onSession: (session: Session) => void }) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      if (mode === "register") await register(email.trim(), password, fullName.trim());
      const token = await login(email.trim(), password);
      const org = await ensureOrg(token);
      onSession({ token, orgId: org.id });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to complete sign in.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="rag-auth-screen">
      <div className="rag-auth-orbit orbit-one" />
      <div className="rag-auth-orbit orbit-two" />
      <section className="rag-auth-card">
        <Brand />
        <div className="rag-auth-intro">
          <span className="rag-kicker">PRIVATE KNOWLEDGE, MADE USEFUL</span>
          <h1>Ask better questions.<br /><em>See the evidence.</em></h1>
          <p>Bring your team’s documents into one searchable space. Get streamed answers with source passages you can inspect.</p>
        </div>
        <div className="rag-auth-tabs" role="tablist" aria-label="Account access">
          <button type="button" role="tab" aria-selected={mode === "login"} className={mode === "login" ? "active" : ""} onClick={() => { setMode("login"); setError(""); }}>Sign in</button>
          <button type="button" role="tab" aria-selected={mode === "register"} className={mode === "register" ? "active" : ""} onClick={() => { setMode("register"); setError(""); }}>Create account</button>
        </div>
        <form onSubmit={submit} className="rag-auth-form">
          {mode === "register" && (
            <label className="rag-field"><span>Full name <small>Optional</small></span><input value={fullName} onChange={event => setFullName(event.target.value)} autoComplete="name" maxLength={120} /></label>
          )}
          <label className="rag-field"><span>Email address</span><input type="email" required value={email} onChange={event => setEmail(event.target.value)} autoComplete="email" placeholder="you@company.com" /></label>
          <label className="rag-field"><span>Password</span><input type="password" required minLength={8} value={password} onChange={event => setPassword(event.target.value)} autoComplete={mode === "login" ? "current-password" : "new-password"} placeholder="Your password" /></label>
          {error && <div className="rag-alert error" role="alert">{error}</div>}
          <button className="rag-button primary full" disabled={busy}>{busy ? <><span className="rag-spinner" /> Connecting…</> : mode === "login" ? "Enter workspace" : "Create workspace"}<span aria-hidden="true">↗</span></button>
        </form>
        <div className="rag-auth-note"><span className="secure-dot" /> Organization-scoped access · Source-linked responses</div>
      </section>
      <p className="rag-auth-caption">RETRIEVAL FIRST. EVIDENCE ALWAYS.</p>
    </main>
  );
}

export default function Home() {
  const [session, setSession] = useState<Session | null>(null);
  const [ready, setReady] = useState(false);
  const [view, setView] = useState<"chat" | "documents">("chat");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    setSession(loadSession());
    setReady(true);
  }, []);

  const save = useCallback((next: Session | null) => {
    setSession(next);
    setNotice("");
    try {
      if (next) localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
      else localStorage.removeItem(STORAGE_KEY);
    } catch {
      setNotice("Browser storage is unavailable. Your session will last until this page is closed.");
    }
  }, []);

  const logout = useCallback(() => save(null), [save]);

  if (!ready) return <main className="rag-boot"><span className="rag-spinner" /><span>Preparing your workspace…</span></main>;
  if (!session) return <AuthForm onSession={save} />;

  return (
    <main className="rag-app">
      <header className="rag-topbar">
        <Brand />
        <div className="rag-topbar-center"><span className="rag-live-indicator" /><span>SECURE WORKSPACE</span><i /> <span>HYBRID RETRIEVAL</span></div>
        <div className="rag-topbar-actions">
          <Link className="rag-api-nav-link" href="/api-reference">API reference <span aria-hidden="true">↗</span></Link>
          <span className="rag-org-chip"><span className="org-dot" />ORG {session.orgId.slice(0, 8)}</span>
          <button className="rag-logout" onClick={logout}>Sign out <span aria-hidden="true">↗</span></button>
        </div>
      </header>

      <section className="rag-page-heading">
        <div>
          <span className="rag-kicker">DOCUMENT INTELLIGENCE / WORKSPACE</span>
          <h1>Find the signal<br /><em>in your knowledge.</em></h1>
          <p>Ask across your organization’s documents. Every response streams with inspectable sources, not unsupported guesses.</p>
        </div>
        <div className="rag-heading-stats">
          <div><strong>01</strong><span>INGEST</span></div><i />
          <div><strong>02</strong><span>RETRIEVE</span></div><i />
          <div><strong>03</strong><span>VERIFY</span></div>
        </div>
      </section>

      {notice && <div className="rag-alert info" role="status">{notice}</div>}

      <div className="rag-mobile-tabs" role="tablist" aria-label="Workspace view">
        <button role="tab" aria-selected={view === "chat"} className={view === "chat" ? "active" : ""} onClick={() => setView("chat")}>Ask questions</button>
        <button role="tab" aria-selected={view === "documents"} className={view === "documents" ? "active" : ""} onClick={() => setView("documents")}>Documents</button>
      </div>

      <div className="rag-workspace-grid">
        <aside className={`rag-docs-column ${view === "documents" ? "mobile-visible" : ""}`}>
          <Documents session={session} onUnauthorized={logout} />
        </aside>
        <section className={`rag-chat-column ${view === "chat" ? "mobile-visible" : ""}`}>
          <Chat session={session} onUnauthorized={logout} />
        </section>
      </div>

      <footer className="rag-footer">
        <span>ARCHIVE / RAG <i /> PRIVATE DOCUMENT INTELLIGENCE</span>
        <span>HYBRID SEARCH · ORGANIZATION SCOPE · SOURCE CITATIONS</span>
      </footer>
    </main>
  );
}
