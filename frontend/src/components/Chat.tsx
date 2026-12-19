"use client";

import { useEffect, useRef, useState } from "react";
import { getConversationMessages, listConversations, streamChat, type Citation, type Session } from "@/lib/api";

type Turn = {
  id: number;
  question: string;
  answer: string;
  citations: Citation[];
  insufficient: boolean;
  error?: string;
};

const suggestions = [
  "Summarize the key points in these documents.",
  "What policies or requirements should I know about?",
  "Compare the guidance across the available sources.",
];

function CitationCard({ citation }: { citation: Citation }) {
  const score = Number.isFinite(citation.score) ? citation.score.toFixed(4) : "n/a";
  return (
    <article className="rag-citation-card">
      <div className="rag-citation-top">
        <span className="rag-citation-rank">SOURCE {String(citation.rank).padStart(2, "0")}</span>
        <span className="rag-citation-match">SCORE {score}</span>
      </div>
      <strong>{citation.filename ?? `Document ${citation.document_id}`}</strong>
      {citation.chunk_index != null && <span className="rag-citation-chunk">CHUNK {citation.chunk_index + 1}</span>}
      <p>{citation.text}</p>
    </article>
  );
}

export function Chat({ session, onUnauthorized }: { session: Session; onUnauthorized: () => void }) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [input, setInput] = useState("");
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [copiedId, setCopiedId] = useState<number | null>(null);
  const [loadedDemoTitle, setLoadedDemoTitle] = useState<string | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const nextId = useRef(1);
  const userStarted = useRef(false);

  // Load the saved sample walkthrough for each seeded account. This uses the
  // normal conversation API, so the displayed answers and citations are the
  // same persisted records returned by the backend rather than mock UI data.
  useEffect(() => {
    let active = true;

    async function loadDemoConversation() {
      try {
        const result = await listConversations(session);
        const demo = result.conversations.find(
          item => item.metadata?.demo_seed_version === 1,
        );
        if (!demo) return;

        const messages = await getConversationMessages(session, demo.id);
        if (!active || userStarted.current) return;

        const loadedTurns: Turn[] = [];
        let pendingQuestion: string | null = null;

        for (const message of messages) {
          if (message.role === "user") {
            pendingQuestion = message.content;
            continue;
          }
          if (message.role !== "assistant" || pendingQuestion === null) continue;

          loadedTurns.push({
            id: loadedTurns.length + 1,
            question: pendingQuestion,
            answer: message.content,
            citations: message.citations ?? [],
            insufficient: Boolean(message.metadata?.insufficient_evidence),
          });
          pendingQuestion = null;
        }

        if (!loadedTurns.length) return;
        setConversationId(demo.id);
        setLoadedDemoTitle(demo.title || "Operations policy walkthrough");
        setTurns(loadedTurns);
        nextId.current = loadedTurns.length + 1;
      } catch (cause) {
        const message = cause instanceof Error ? cause.message : "";
        if (message.startsWith("401")) onUnauthorized();
        // Missing demo data is normal for accounts created outside the seed flow.
      }
    }

    void loadDemoConversation();
    return () => { active = false; };
  }, [session, onUnauthorized]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [turns, busy]);

  function patchTurn(id: number, fn: (turn: Turn) => Turn) {
    setTurns((previous) => previous.map((turn) => turn.id === id ? fn(turn) : turn));
  }

  async function send(event?: React.FormEvent) {
    event?.preventDefault();
    const question = input.trim();
    if (!question || busy) return;

    userStarted.current = true;
    const id = nextId.current++;
    setInput("");
    setBusy(true);
    setTurns((previous) => [...previous, { id, question, answer: "", citations: [], insufficient: false }]);
    try {
      await streamChat(session, question, conversationId, {
        onStart: setConversationId,
        onToken: (text) => patchTurn(id, (turn) => ({ ...turn, answer: turn.answer + text })),
        onCitation: (citation) => patchTurn(id, (turn) => ({
          ...turn,
          citations: turn.citations.some((item) => item.chunk_id === citation.chunk_id)
            ? turn.citations
            : [...turn.citations, citation],
        })),
        onEnd: ({ insufficient_evidence }) => patchTurn(id, (turn) => ({ ...turn, insufficient: insufficient_evidence })),
        onError: (message) => {
          if (message.startsWith("401")) onUnauthorized();
          patchTurn(id, (turn) => ({ ...turn, error: message }));
        },
      });
    } catch (cause) {
      const message = cause instanceof Error ? cause.message : "The request could not be completed.";
      if (message.startsWith("401")) onUnauthorized();
      patchTurn(id, (turn) => ({ ...turn, error: message }));
    } finally {
      setBusy(false);
      inputRef.current?.focus();
    }
  }

  function newConversation() {
    if (busy) return;
    userStarted.current = true;
    setConversationId(null);
    setLoadedDemoTitle(null);
    setTurns([]);
    setInput("");
    inputRef.current?.focus();
  }

  async function copyAnswer(turn: Turn) {
    if (!turn.answer || !navigator.clipboard) return;
    try {
      await navigator.clipboard.writeText(turn.answer);
      setCopiedId(turn.id);
      window.setTimeout(() => setCopiedId((current) => current === turn.id ? null : current), 1600);
    } catch {
      patchTurn(turn.id, (item) => ({ ...item, error: "Your browser did not allow copying this answer." }));
    }
  }

  return (
    <section className="rag-panel rag-chat-panel">
      <div className="rag-chat-heading">
        <div><span className="rag-kicker">RETRIEVAL CONSOLE</span><h2>Ask your knowledge base</h2><p>Responses stream as they are generated. Open any citation to inspect its source passage.</p></div>
        <div className={`rag-stream-status ${busy ? "streaming" : "idle"}`}><i />{busy ? "STREAMING" : "READY"}</div>
      </div>

      <div className="rag-chat-toolbar">
        <div className="rag-conversation-label"><span className="rag-conversation-dot" />{loadedDemoTitle ? `DEMO / ${loadedDemoTitle.toUpperCase()}` : conversationId ? `CONVERSATION ${conversationId.slice(0, 8)}` : "NEW CONVERSATION"}</div>
        <button className="rag-text-button" onClick={newConversation} disabled={busy || turns.length === 0}>＋ New thread</button>
      </div>

      <div className="rag-message-stream" ref={scrollRef} aria-live="polite" aria-relevant="additions text">
        {turns.length === 0 ? (
          <div className="rag-chat-empty">
            <div className="rag-chat-orb"><span /><i /><b /></div>
            <span className="rag-kicker">READY WHEN YOU ARE</span>
            <h3>Start with a question.</h3>
            <p>Your documents are retrieved first. Answers arrive with the source passages that support them.</p>
            <div className="rag-suggestion-list">
              {suggestions.map((suggestion, index) => <button type="button" key={suggestion} onClick={() => { setInput(suggestion); inputRef.current?.focus(); }}><span>0{index + 1}</span>{suggestion}<b>↗</b></button>)}
            </div>
          </div>
        ) : turns.map((turn) => (
          <div className="rag-turn" key={turn.id}>
            <div className="rag-user-message">
              <span className="rag-user-avatar">YOU</span>
              <div><span className="rag-message-label">YOUR QUESTION</span><p>{turn.question}</p></div>
            </div>
            <div className="rag-assistant-message">
              <div className="rag-assistant-avatar"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2.8 20 6v6.4c0 4.5-3 7.7-8 9.8-5-2.1-8-5.3-8-9.8V6l8-3.2Z" /><path d="m8.5 12 2.2 2.2 4.8-4.8" /></svg></div>
              <div className="rag-answer-body">
                <div className="rag-message-label answer-label">GROUNDED RESPONSE <span>·</span> {turn.citations.length} SOURCES</div>
                {turn.answer ? <p className="rag-answer-text">{turn.answer}</p> : busy && turn.id === turns[turns.length - 1].id ? <p className="rag-generating"><span className="rag-typing"><i /><i /><i /></span>Retrieving context and composing response…</p> : null}
                {turn.insufficient && <div className="rag-evidence-warning"><span>!</span><div><strong>Insufficient evidence</strong><small>No relevant passages met the evidence threshold, so a generative answer was not requested.</small></div></div>}
                {turn.error && <div className="rag-alert error" role="alert">{turn.error}</div>}
                {turn.citations.length > 0 && (
                  <div className="rag-citations">
                    <div className="rag-citations-heading"><span>SOURCE EVIDENCE</span><span>{turn.citations.length} PASSAGES</span></div>
                    {turn.citations.map((citation) => <CitationCard key={citation.chunk_id} citation={citation} />)}
                  </div>
                )}
                {turn.answer && <div className="rag-answer-actions"><button onClick={() => void copyAnswer(turn)}>{copiedId === turn.id ? "✓ Copied" : "Copy response"}</button><span>Evidence-linked output</span></div>}
              </div>
            </div>
          </div>
        ))}
        {busy && turns.length > 0 && <div className="rag-streaming-footer"><span className="rag-live-indicator" /> GENERATING RESPONSE</div>}
      </div>

      <form className="rag-composer" onSubmit={(event) => void send(event)}>
        <div className="rag-composer-top"><span>ASK A QUESTION</span><span>{input.length}/1000</span></div>
        <textarea
          ref={inputRef}
          value={input}
          onChange={(event) => setInput(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); void send(); }
          }}
          placeholder="Ask something about your documents…"
          maxLength={1000}
          rows={2}
          aria-label="Question"
          disabled={busy}
        />
        <div className="rag-composer-bottom"><span><kbd>Enter</kbd> to send · <kbd>Shift + Enter</kbd> for a new line</span><button className="rag-send-button" type="submit" disabled={busy || !input.trim()}>{busy ? <span className="rag-spinner" /> : "Send question"}<span aria-hidden="true">↗</span></button></div>
      </form>
    </section>
  );
}
