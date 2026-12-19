"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { canManageDocuments, deleteDocument, listDocuments, uploadDocument, type Doc, type Session } from "@/lib/api";

function FileGlyph() {
  return <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 3.75h6.5L19 9.2v10.05A1.75 1.75 0 0 1 17.25 21h-10.5A1.75 1.75 0 0 1 5 19.25V5.5A1.75 1.75 0 0 1 6.75 3.75Z" /><path d="M13 4v5.5h5.5M8.5 13h7M8.5 16.5h7" /></svg>;
}

function statusLabel(status: Doc["status"]) {
  if (status === "ready") return "Indexed";
  if (status === "processing") return "Processing";
  return "Needs attention";
}

export function Documents({ session, onUnauthorized }: { session: Session; onUnauthorized: () => void }) {
  const [docs, setDocs] = useState<Doc[]>([]);
  const [visibility, setVisibility] = useState<"organization" | "private">("organization");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [uploading, setUploading] = useState(false);
  const [loading, setLoading] = useState(true);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const canManage = canManageDocuments(session);

  const handleError = useCallback((cause: unknown, fallback: string) => {
    const message = cause instanceof Error ? cause.message : fallback;
    if (message.startsWith("401")) onUnauthorized();
    else setError(message);
  }, [onUnauthorized]);

  const refresh = useCallback(async () => {
    try {
      setDocs(await listDocuments(session));
      setError("");
    } catch (cause) {
      handleError(cause, "Could not load documents.");
    } finally {
      setLoading(false);
    }
  }, [session, handleError]);

  useEffect(() => { void refresh(); }, [refresh]);

  const pending = docs.some((document) => document.status === "processing");
  useEffect(() => {
    if (!pending) return;
    const timer = window.setInterval(() => { void refresh(); }, 3000);
    return () => window.clearInterval(timer);
  }, [pending, refresh]);

  async function onFile(file?: File) {
    if (!file || uploading) return;
    setError("");
    setSuccess("");
    setUploading(true);
    try {
      const result = await uploadDocument(session, file, visibility);
      setSuccess(result.message || `${file.name} added to the ingestion queue.`);
      await refresh();
    } catch (cause) {
      handleError(cause, "Upload failed. Please try again.");
    } finally {
      setUploading(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  async function remove(document: Doc) {
    if (!window.confirm(`Delete “${document.filename}” and its indexed content?`)) return;
    setError("");
    setSuccess("");
    try {
      await deleteDocument(session, document.id);
      setSuccess(`${document.filename} was deleted.`);
      await refresh();
    } catch (cause) {
      handleError(cause, "Could not delete this document.");
    }
  }

  return (
    <section className="rag-panel rag-documents-panel">
      <div className="rag-panel-heading">
        <div><span className="rag-kicker">DOCUMENT LIBRARY</span><h2>Source documents</h2><p>Manage the material available to your retrieval workspace.</p></div>
        <span className="rag-count-badge">{docs.length.toString().padStart(2, "0")} <small>FILES</small></span>
      </div>

      <div className="rag-upload-settings" hidden={!canManage}>
        <label htmlFor="rag-visibility">Sharing</label>
        <select id="rag-visibility" value={visibility} onChange={(event) => setVisibility(event.target.value as "organization" | "private")}>
          <option value="organization">Organization shared</option>
          <option value="private">Private to me</option>
        </select>
      </div>

      <div
        className={`rag-dropzone ${dragging ? "dragging" : ""} ${uploading ? "uploading" : ""}`} hidden={!canManage}
        onDragOver={(event) => { event.preventDefault(); setDragging(true); }}
        onDragLeave={(event) => { if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setDragging(false); }}
        onDrop={(event) => { event.preventDefault(); setDragging(false); void onFile(event.dataTransfer.files?.[0]); }}
      >
        <input
          ref={inputRef}
          id="rag-file-input"
          type="file"
          accept=".pdf,.md,.txt,.docx,application/pdf,text/markdown,text/plain,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
          onChange={(event) => void onFile(event.target.files?.[0])}
          disabled={uploading}
          className="rag-visually-hidden"
          disabled={!canManage || uploading}
        />
        <div className="rag-upload-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 16V4m0 0L7.5 8.5M12 4l4.5 4.5M4.5 15.5v3A2 2 0 0 0 6.5 20.5h11a2 2 0 0 0 2-2v-3" /></svg></div>
        <strong>{uploading ? "Adding your document…" : "Drop a document here"}</strong>
        <span>PDF · DOCX · Markdown · TXT</span>
        <label className="rag-button secondary" htmlFor="rag-file-input">{uploading ? <span className="rag-spinner" /> : "Choose file"}</label>
        <small>Documents are added to this browser's local demo library. Nothing is uploaded.</small>
      </div>

      {!canManage && <div className="rag-alert info" role="status">Read-only demo account. You can inspect shared documents and citations, but uploads and deletions are disabled.</div>}
      {error && <div className="rag-alert error" role="alert">{error}</div>}
      {success && <div className="rag-alert success" role="status">{success}</div>}

      <div className="rag-document-list-heading"><span>Documents</span><span>{docs.length} total</span></div>
      <div className="rag-document-list" aria-live="polite">
        {loading ? (
          <div className="rag-document-skeletons">{[1, 2, 3].map((item) => <div key={item} className="rag-document-skeleton" />)}</div>
        ) : docs.length === 0 ? (
          <div className="rag-empty-documents"><FileGlyph /><strong>No sources yet</strong><p>Add a guide, policy, or handbook to start asking evidence-based questions.</p></div>
        ) : docs.map((document) => (
          <article className="rag-document-row" key={document.id}>
            <div className="rag-file-icon"><FileGlyph /></div>
            <div className="rag-document-meta">
              <strong title={document.filename}>{document.filename}</strong>
              <span>{document.chunk_count} chunks <i /> {document.visibility === "private" ? "Private" : "Organization"}</span>
              {document.error_message && <small className="rag-document-error">{document.error_message}</small>}
            </div>
            <div className={`rag-doc-status ${document.status}`}><i />{statusLabel(document.status)}</div>
            {canManage && <button className="rag-delete-button" onClick={() => void remove(document)} aria-label={`Delete ${document.filename}`} title="Delete document">×</button>}
          </article>
        ))}
      </div>
      <div className="rag-documents-foot"><span><span className="secure-dot" /> Access checked</span><span>Scope checked on every request</span></div>
    </section>
  );
}
