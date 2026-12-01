"use client";

import { useCallback, useEffect, useState } from "react";
import { deleteDocument, listDocuments, uploadDocument, type Doc, type Session } from "@/lib/api";

export function Documents({ session, onUnauthorized }: { session: Session; onUnauthorized: () => void }) {
  const [docs, setDocs] = useState<Doc[]>([]);
  const [visibility, setVisibility] = useState("organization");
  const [error, setError] = useState("");
  const [uploading, setUploading] = useState(false);

  const refresh = useCallback(async () => {
    try {
      setDocs(await listDocuments(session));
      setError("");
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to load documents";
      if (msg.startsWith("401")) onUnauthorized();
      else setError(msg);
    }
  }, [session, onUnauthorized]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  // Poll while anything is still being ingested
  const pending = docs.some((d) => d.status === "processing");
  useEffect(() => {
    if (!pending) return;
    const t = setInterval(refresh, 3000);
    return () => clearInterval(t);
  }, [pending, refresh]);

  async function onFile(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setUploading(true);
    try {
      await uploadDocument(session, file, visibility);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  }

  async function remove(id: string) {
    try {
      await deleteDocument(session, id);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    }
  }

  return (
    <section>
      <h2 style={{ fontSize: 16 }}>Documents</h2>
      <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
        <select value={visibility} onChange={(e) => setVisibility(e.target.value)}>
          <option value="organization">Visible to my organization</option>
          <option value="private">Private (only me)</option>
        </select>
        <input type="file" accept=".pdf,.md,.txt,.docx" onChange={onFile} disabled={uploading} />
      </div>
      {error && <p style={{ color: "#b00020" }}>{error}</p>}
      <ul style={{ listStyle: "none", padding: 0 }}>
        {docs.map((d) => (
          <li key={d.id} style={{ padding: "8px 0", borderBottom: "1px solid #ddd" }}>
            <strong>{d.filename}</strong>{" "}
            <small>
              {d.status}
              {d.status === "ready" && ` · ${d.chunk_count} chunks`} · {d.visibility}
            </small>
            {d.error_message && <div style={{ color: "#b00020", fontSize: 12 }}>{d.error_message}</div>}
            <button onClick={() => remove(d.id)} style={{ marginLeft: 8 }}>
              Delete
            </button>
          </li>
        ))}
        {docs.length === 0 && <li>No documents yet.</li>}
      </ul>
    </section>
  );
}
