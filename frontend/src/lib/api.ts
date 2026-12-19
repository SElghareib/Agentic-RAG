// Thin client for the RAG backend. Browser-side only (uses localStorage).

// Temporary local-development configuration: call the backend directly.
// Docker Compose publishes the backend on host port 8003. The backend CORS
// configuration must allow the frontend origin (http://localhost:3002).
// Restore a same-origin proxy or configure a public API URL before deployment.
// Keep browser traffic on the frontend origin. Next.js forwards these requests
// to the private backend service (backend:8000 inside Docker Compose), so the
// browser never needs a host-port assumption or backend CORS configuration.
export const API_URL = "/backend-api";
const API = `${API_URL}/api/v1`;

export type Org = { id: string; name: string };
export type Doc = {
  id: string;
  filename: string;
  status: "processing" | "ready" | "failed";
  visibility: "organization" | "private";
  chunk_count: number;
  error_message: string | null;
};
export type Citation = {
  chunk_id: string;
  document_id: string;
  text: string;
  score: number;
  rank: number;
  filename?: string | null;
  chunk_index?: number | null;
};

export type Session = { token: string; orgId: string };

export type ConversationSummary = {
  id: string;
  title: string | null;
  metadata?: Record<string, unknown> | null;
};
export type StoredMessage = {
  id: string;
  role: string;
  content: string;
  citations?: Citation[] | null;
  metadata?: Record<string, unknown> | null;
};


async function request<T>(path: string, session: Partial<Session>, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (session.token) headers.set("Authorization", `Bearer ${session.token}`);
  if (session.orgId) headers.set("X-Organization-ID", session.orgId);
  const res = await fetch(`${API}${path}`, { ...init, headers });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail ?? body);
    } catch {
      /* non-JSON error body */
    }
    throw new Error(`${res.status}: ${detail}`);
  }
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T);
}

export async function register(email: string, password: string, fullName: string) {
  await request("/auth/register", {}, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password, full_name: fullName || null }),
  });
}

export async function login(email: string, password: string): Promise<string> {
  const body = new URLSearchParams({ username: email, password });
  const out = await request<{ access_token: string }>("/auth/login", {}, { method: "POST", body });
  return out.access_token;
}

export async function ensureOrg(token: string): Promise<Org> {
  const orgs = await request<Org[]>("/auth/organizations", { token });
  // Seeded portfolio users can already belong to a personal organization.
  // Prefer the shared demo workspace so the first sign-in lands on the sample data.
  const demoOrg = orgs.find(org => org.name === "Platform Demo Workspace");
  if (demoOrg) return demoOrg;
  if (orgs.length > 0) return orgs[0];
  return request<Org>("/auth/organizations", { token }, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name: "My workspace" }),
  });
}

export async function listConversations(s: Session) {
  return request<{ conversations: ConversationSummary[]; total: number }>(
    "/conversations/?limit=100",
    s,
  );
}

export async function getConversationMessages(s: Session, conversationId: string) {
  return request<StoredMessage[]>(
    `/conversations/${conversationId}/messages?limit=100`,
    s,
  );
}

export async function listDocuments(s: Session): Promise<Doc[]> {
  const out = await request<{ documents: Doc[] }>("/documents/?limit=100", s);
  return out.documents;
}

export async function uploadDocument(s: Session, file: File, visibility: string) {
  const form = new FormData();
  form.append("file", file);
  form.append("visibility", visibility);
  return request<{ id: string; status: string; message: string }>("/documents/", s, { method: "POST", body: form });
}

export async function deleteDocument(s: Session, id: string) {
  await request<void>(`/documents/${id}`, s, { method: "DELETE" });
}

export type StreamHandlers = {
  onStart: (conversationId: string) => void;
  onToken: (text: string) => void;
  onCitation: (c: Citation) => void;
  onEnd: (info: { insufficient_evidence: boolean }) => void;
  onError: (message: string) => void;
};

/** POST /chat/stream and dispatch the server-sent events (`data: {json}\n\n`). */
export async function streamChat(
  s: Session,
  query: string,
  conversationId: string | null,
  h: StreamHandlers,
): Promise<void> {
  const res = await fetch(`${API}/chat/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${s.token}`,
      "X-Organization-ID": s.orgId,
    },
    body: JSON.stringify({ query, conversation_id: conversationId }),
  });
  if (!res.ok || !res.body) {
    h.onError(`${res.status}: ${res.statusText}`);
    return;
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let sep: number;
    while ((sep = buffer.indexOf("\n\n")) !== -1) {
      const raw = buffer.slice(0, sep);
      buffer = buffer.slice(sep + 2);
      if (!raw.startsWith("data:")) continue;
      let event: any;
      try {
        event = JSON.parse(raw.slice(5).trim());
      } catch {
        continue;
      }
      switch (event.type) {
        case "start": h.onStart(event.conversation_id); break;
        case "token": h.onToken(event.data); break;
        case "citation": h.onCitation(event.data); break;
        case "end": h.onEnd({ insufficient_evidence: !!event.insufficient_evidence }); break;
        case "error": h.onError(String(event.data)); break;
      }
    }
  }
}
