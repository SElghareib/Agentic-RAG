"use client";

import { useState } from "react";
import { streamChat, type Citation, type Session } from "@/lib/api";

type Turn = {
  question: string;
  answer: string;
  citations: Citation[];
  insufficient: boolean;
  error?: string;
};

export function Chat({ session }: { session: Session }) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [input, setInput] = useState("");
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Update the last turn in place as events arrive
  function patchLast(fn: (t: Turn) => Turn) {
    setTurns((prev) => prev.map((t, i) => (i === prev.length - 1 ? fn(t) : t)));
  }

  async function send(e: React.FormEvent) {
    e.preventDefault();
    const question = input.trim();
    if (!question || busy) return;
    setInput("");
    setBusy(true);
    setTurns((prev) => [...prev, { question, answer: "", citations: [], insufficient: false }]);
    try {
      await streamChat(session, question, conversationId, {
        onStart: setConversationId,
        onToken: (text) => patchLast((t) => ({ ...t, answer: t.answer + text })),
        onCitation: (c) => patchLast((t) => ({ ...t, citations: [...t.citations, c] })),
        onEnd: ({ insufficient_evidence }) => patchLast((t) => ({ ...t, insufficient: insufficient_evidence })),
        onError: (message) => patchLast((t) => ({ ...t, error: message })),
      });
    } catch (err) {
      patchLast((t) => ({ ...t, error: err instanceof Error ? err.message : "Request failed" }));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section>
      <h2 style={{ fontSize: 16 }}>
        Chat{" "}
        {conversationId && (
          <button
            onClick={() => {
              setConversationId(null);
              setTurns([]);
            }}
          >
            New conversation
          </button>
        )}
      </h2>
      <div style={{ minHeight: 300 }}>
        {turns.map((t, i) => (
          <div key={i} style={{ marginBottom: 16 }}>
            <p style={{ fontWeight: 600 }}>{t.question}</p>
            <p style={{ whiteSpace: "pre-wrap" }}>{t.answer || (busy && i === turns.length - 1 ? "…" : "")}</p>
            {t.insufficient && <small>No relevant passages were found, so the model was not called.</small>}
            {t.error && <p style={{ color: "#b00020" }}>{t.error}</p>}
            {t.citations.length > 0 && (
              <details>
                <summary>{t.citations.length} source(s)</summary>
                <ol>
                  {t.citations.map((c) => (
                    <li key={c.chunk_id} value={c.rank}>
                      <strong>{c.filename ?? c.document_id}</strong>
                      {c.chunk_index != null && ` · chunk ${c.chunk_index}`}
                      <div style={{ fontSize: 12, color: "#555" }}>{c.text}</div>
                    </li>
                  ))}
                </ol>
              </details>
            )}
          </div>
        ))}
      </div>
      <form onSubmit={send} style={{ display: "flex", gap: 8 }}>
        <input
          style={{ flex: 1 }}
          placeholder="Ask about your documents…"
          value={input}
          maxLength={1000}
          onChange={(e) => setInput(e.target.value)}
        />
        <button disabled={busy}>Send</button>
      </form>
    </section>
  );
}
