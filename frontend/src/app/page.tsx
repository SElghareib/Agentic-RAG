"use client";

import Link from "next/link";

import { useCallback, useEffect, useState } from "react";
import { Chat } from "@/components/Chat";
import { Documents } from "@/components/Documents";
import { ensureOrg, login, register, type Session } from "@/lib/api";

const STORAGE_KEY = "rag.frontend-demo.session.v1";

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
      <span className="rag-brand-copy"><strong>ARCHIVE<span> / </span>RAG</strong><small>DOCUMENT RESEARCH</small></span>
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

      <section className="rag-auth-card">
        <Brand />
        <div className="rag-auth-intro">
          <span className="rag-kicker">DOCUMENT RESEARCH / PRIVATE WORKSPACE</span>
          <h1>Find what matters.<br /><em>Keep the evidence.</em></h1>
          <p>Search the material your team already trusts. Review the source passages alongside every answer.</p>
        </div>
        <div className="rag-auth-tabs" role="tablist" aria-label="Account access">
          <button type="button" role="tab" aria-selected={mode === "login"} className={mode === "login" ? "active" : ""} onClick={() => { setMode("login"); setError(""); }}>Sign in</button>
          <button type="button" role="tab" aria-selected={mode === "register"} className={mode === "register" ? "active" : ""} onClick={() => { setMode("register"); setError(""); }}>Create account</button>
        </div>
        {mode === "login" && <div className="rag-demo-access">
          <span>QUICK DEMO ACCESS</span>
          <div>
            <button type="button" onClick={() => { setEmail("admin@nexus.dev"); setPassword("NexusAdmin123!"); }}>Owner</button>
            <button type="button" onClick={() => { setEmail("operator@nexus.dev"); setPassword("NexusOperator123!"); }}>Operator</button>
            <button type="button" onClick={() => { setEmail("viewer@nexus.dev"); setPassword("NexusViewer123!"); }}>Viewer</button>
          </div>
          <small>Sample accounts · No real authentication or backend connection</small>
        </div>}
        <form onSubmit={submit} className="rag-auth-form">
          {mode === "register" && (
            <label className="rag-field"><span>Full name <small>Optional</small></span><input value={fullName} onChange={event => setFullName(event.target.value)} autoComplete="name" maxLength={120} /></label>
          )}
          <label className="rag-field"><span>Email address</span><input type="email" required value={email} onChange={event => setEmail(event.target.value)} autoComplete="email" placeholder="you@company.com" /></label>
          <label className="rag-field"><span>Password</span><input type="password" required minLength={8} value={password} onChange={event => setPassword(event.target.value)} autoComplete={mode === "login" ? "current-password" : "new-password"} placeholder="Your password" /></label>
          {error && <div className="rag-alert error" role="alert">{error}</div>}
          <button className="rag-button primary full" disabled={busy}>{busy ? <><span className="rag-spinner" /> Connecting…</> : mode === "login" ? "Enter workspace" : "Create workspace"}<span aria-hidden="true">↗</span></button>
        </form>
        <div className="rag-auth-note"><span className="secure-dot" /> Frontend-only showcase · Mock documents, answers and citations</div>
      </section>
      <p className="rag-auth-caption">PRIVATE DOCUMENTS · TRACEABLE ANSWERS</p>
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
        <div className="rag-topbar-context"><span>Organization workspace</span><i /><span>Source-linked search</span><b className="rag-demo-chip">DEMO · MOCK DATA</b></div>
        <div className="rag-topbar-actions">
          <Link className="rag-api-nav-link" href="/api-reference">API reference <span aria-hidden="true">↗</span></Link>
          <span className="rag-org-chip"><span className="org-dot" />ORG {session.orgId.slice(0, 8)}</span>
          <button className="rag-logout" onClick={logout}>Sign out <span aria-hidden="true">↗</span></button>
        </div>
      </header>

      <section className="rag-page-heading">
        <div>
          <span className="rag-kicker">RESEARCH WORKSPACE</span>
          <h1>Search your documents.<br /><em>Keep the source in view.</em></h1>
          <p>Find relevant passages across shared and private sources. Each answer keeps its citations beside the response.</p>
        </div>
        <aside className="rag-heading-note">
          <strong>Evidence stays in view</strong>
          <span>Open a citation to inspect its source passage, file name and chunk reference.</span>
        </aside>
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
        <span>ARCHIVE / RAG <i /> DOCUMENT RESEARCH</span>
        <span>LOCAL MOCK RETRIEVAL · SAMPLE DATA · NO BACKEND</span>
      </footer>
    </main>
  );
}
