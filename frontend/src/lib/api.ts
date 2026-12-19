// Browser-only demonstration data layer.
//
// This branch deliberately has no backend integration. Authentication, document
// management, retrieval, conversation history, and citations are simulated in
// the browser and persisted in localStorage. Do not use this module as a
// production API client.

export type Org = { id: string; name: string };
export type Doc = {
  id: string;
  filename: string;
  status: "processing" | "ready" | "failed";
  visibility: "organization" | "private";
  chunk_count: number;
  error_message: string | null;
  content?: string;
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

type DemoRole = "owner" | "admin" | "viewer" | "member";
type DemoUser = { email: string; password: string; fullName: string; role: DemoRole };
type DemoConversation = ConversationSummary & { messages: StoredMessage[] };
type DemoStore = {
  users: DemoUser[];
  documents: Doc[];
  conversations: DemoConversation[];
  nextDocumentId: number;
  nextConversationId: number;
  nextMessageId: number;
};

const STORE_KEY = "agentic-rag.frontend-demo.v1";
const DEMO_ORG: Org = { id: "00000000-0000-0000-0000-000000000001", name: "Platform Demo Workspace" };

const DEMO_DOCUMENTS: Doc[] = [
  {
    id: "doc-001",
    filename: "returns-and-refunds.md",
    status: "ready",
    visibility: "organization",
    chunk_count: 3,
    error_message: null,
    content: "Unused items may be returned within 30 calendar days of confirmed delivery. The item must be in its original packaging and include the order reference. Final-sale items are not eligible for a standard return. Refunds are issued to the original payment method within five business days after the return is received and inspection is approved. Damaged or incorrect deliveries require the order reference and clear photographs.",
  },
  {
    id: "doc-002",
    filename: "fulfilment-and-delivery.md",
    status: "ready",
    visibility: "organization",
    chunk_count: 3,
    error_message: null,
    content: "A paid order with reserved inventory should enter picking promptly. The warehouse target is to complete picking and packing within one business day after payment confirmation and inventory reservation. Standard domestic delivery typically takes two to five business days from dispatch. A tracking record with no new scan for 48 hours is a delayed-shipment exception. Verify the carrier reference, open a trace, record the case, and notify the customer. Escalate after 72 hours without movement.",
  },
  {
    id: "doc-003",
    filename: "order-exception-playbook.md",
    status: "ready",
    visibility: "organization",
    chunk_count: 2,
    error_message: null,
    content: "When an order is held for address verification, keep it in its current held state. Compare the submitted address with the customer's latest confirmed details, record the discrepancy, and request clarification. Do not edit the shipping destination or release the hold based on an unverified message. Preserve carrier references, delivery scans, photographs, and the condition of packaging during an exception investigation.",
  },
  {
    id: "doc-004",
    filename: "access-and-approval-controls.md",
    status: "ready",
    visibility: "organization",
    chunk_count: 2,
    error_message: null,
    content: "Owners manage the organization. Administrators can manage operational work and review requests, subject to the rule that an administrator cannot approve their own request. Members can use shared documents and ask questions. Viewers can inspect documents and saved answers but cannot upload files, delete documents, or decide approvals. A citation is evidence for review, not automatic authorization to perform a business action.",
  },
];

function citation(document: Doc, rank: number, excerpt?: string): Citation {
  return {
    chunk_id: document.id + "-chunk-0",
    document_id: document.id,
    text: excerpt || (document.content || "").slice(0, 520),
    score: [0.9412, 0.8874, 0.8321][(rank - 1) % 3],
    rank,
    filename: document.filename,
    chunk_index: 0,
  };
}

function seedStore(): DemoStore {
  const docs = JSON.parse(JSON.stringify(DEMO_DOCUMENTS)) as Doc[];
  const answers = [
    {
      question: "What is the return window for an unused item?",
      answer: "Unused items may be returned within 30 calendar days of confirmed delivery. They must be in their original packaging and include the order reference. Final-sale items are excluded from the standard return policy.",
      document: docs[0],
    },
    {
      question: "How soon should a standard order be dispatched after payment?",
      answer: "The warehouse target is to complete picking and packing within one business day after payment confirmation and inventory reservation. Standard domestic delivery typically takes two to five business days after dispatch.",
      document: docs[1],
    },
    {
      question: "What should operations do when carrier tracking has no scan for 48 hours?",
      answer: "Treat this as a delayed-shipment exception. Verify the carrier reference, open a carrier trace, record the case in the order timeline, and notify the customer. Escalate to the operations lead if there is still no movement after 72 hours.",
      document: docs[1],
    },
    {
      question: "Who can approve a grounded summary export?",
      answer: "An owner or an authorized administrator can review a governed export. An administrator cannot approve their own request. Members can request an export, while viewers can inspect documents and saved answers but cannot decide approvals.",
      document: docs[3],
    },
    {
      question: "What evidence should be checked before cancelling an order because of an address mismatch?",
      answer: "Keep the address-verification hold in place. Compare the submitted address with the customer's latest confirmed details, record the discrepancy, and request clarification. Verify the current order state and relevant carrier or payment evidence before any protected action.",
      document: docs[2],
    },
  ];

  const messages: StoredMessage[] = [];
  let messageId = 1;
  for (const item of answers) {
    messages.push({
      id: "message-" + messageId++,
      role: "user",
      content: item.question,
      metadata: { demo_seed_version: 1 },
    });
    messages.push({
      id: "message-" + messageId++,
      role: "assistant",
      content: item.answer,
      citations: [citation(item.document, 1)],
      metadata: { demo_seed_version: 1, insufficient_evidence: false, model: "curated-demo-answer" },
    });
  }

  return {
    users: [
      { email: "admin@nexus.dev", password: "NexusAdmin123!", fullName: "Nexus Demo Owner", role: "owner" },
      { email: "operator@nexus.dev", password: "NexusOperator123!", fullName: "Nexus Demo Operator", role: "admin" },
      { email: "viewer@nexus.dev", password: "NexusViewer123!", fullName: "Nexus Demo Viewer", role: "viewer" },
    ],
    documents: docs,
    conversations: [{
      id: "conversation-demo-001",
      title: "Operations policy walkthrough",
      metadata: { demo_seed_version: 1 },
      messages,
    }],
    nextDocumentId: 5,
    nextConversationId: 2,
    nextMessageId: messageId,
  };
}

let volatileStore: DemoStore | null = null;

function readStore(): DemoStore {
  if (typeof window === "undefined") return seedStore();
  try {
    const raw = window.localStorage.getItem(STORE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as DemoStore;
      if (Array.isArray(parsed.users) && Array.isArray(parsed.documents) && Array.isArray(parsed.conversations)) {
        volatileStore = parsed;
        return parsed;
      }
    }
  } catch {
    // Storage can be disabled by browser policy; the in-memory fallback remains usable.
  }
  if (!volatileStore) volatileStore = seedStore();
  writeStore(volatileStore);
  return volatileStore;
}

function writeStore(store: DemoStore): void {
  volatileStore = store;
  try {
    window.localStorage.setItem(STORE_KEY, JSON.stringify(store));
  } catch {
    // Keep the current tab functional when persistent storage is unavailable.
  }
}

function currentUser(session: Pick<Session, "token">): DemoUser {
  const email = session.token.startsWith("demo:") ? session.token.slice(5).toLowerCase() : "";
  const user = readStore().users.find((item) => item.email === email);
  if (!user) throw new Error("401: Demo session expired. Sign in again.");
  return user;
}

function requireEditor(session: Session): DemoUser {
  const user = currentUser(session);
  if (user.role === "viewer") throw new Error("403: Viewer access is read-only. Document changes are disabled.");
  return user;
}

export function canManageDocuments(session: Session): boolean {
  return currentUser(session).role !== "viewer";
}

export async function register(email: string, password: string, fullName: string): Promise<void> {
  const store = readStore();
  const normalized = email.trim().toLowerCase();
  if (store.users.some((user) => user.email === normalized)) {
    throw new Error("409: Email already registered.");
  }
  if (password.length < 8) throw new Error("422: Password must contain at least eight characters.");
  store.users.push({
    email: normalized,
    password,
    fullName: fullName.trim() || normalized.split("@")[0],
    role: "member",
  });
  writeStore(store);
}

export async function login(email: string, password: string): Promise<string> {
  const normalized = email.trim().toLowerCase();
  const user = readStore().users.find((item) => item.email === normalized && item.password === password);
  if (!user) throw new Error("401: Incorrect email or password.");
  return "demo:" + user.email;
}

export async function ensureOrg(token: string): Promise<Org> {
  currentUser({ token });
  return DEMO_ORG;
}

export async function listConversations(session: Session): Promise<{ conversations: ConversationSummary[]; total: number }> {
  currentUser(session);
  const conversations = readStore().conversations.map(({ id, title, metadata }) => ({ id, title, metadata }));
  return { conversations, total: conversations.length };
}

export async function getConversationMessages(session: Session, conversationId: string): Promise<StoredMessage[]> {
  currentUser(session);
  const conversation = readStore().conversations.find((item) => item.id === conversationId);
  if (!conversation) throw new Error("404: Conversation not found.");
  return conversation.messages;
}

export async function listDocuments(session: Session): Promise<Doc[]> {
  const user = currentUser(session);
  return readStore().documents
    .filter((document) => document.visibility === "organization" || user.role !== "viewer")
    .map(({ content: _content, ...document }) => document);
}

export async function uploadDocument(session: Session, file: File, visibility: string): Promise<{ id: string; status: string; message: string }> {
  requireEditor(session);
  if (!file.name.trim()) throw new Error("422: Choose a file with a name.");
  const store = readStore();
  const content = await file.text();
  const id = "doc-" + String(store.nextDocumentId++).padStart(3, "0");
  store.documents.unshift({
    id,
    filename: file.name,
    status: "ready",
    visibility: visibility === "private" ? "private" : "organization",
    chunk_count: Math.max(1, Math.ceil(content.length / 700)),
    error_message: null,
    content,
  });
  writeStore(store);
  return { id, status: "ready", message: file.name + " was added to the local demo library." };
}

export async function deleteDocument(session: Session, id: string): Promise<void> {
  requireEditor(session);
  const store = readStore();
  const before = store.documents.length;
  store.documents = store.documents.filter((document) => document.id !== id);
  if (store.documents.length === before) throw new Error("404: Document not found.");
  writeStore(store);
}

export type StreamHandlers = {
  onStart: (conversationId: string) => void;
  onToken: (text: string) => void;
  onCitation: (citation: Citation) => void;
  onEnd: (info: { insufficient_evidence: boolean }) => void;
  onError: (message: string) => void;
};

function scoreDocument(document: Doc, query: string): number {
  const text = ((document.filename || "") + " " + (document.content || "")).toLowerCase();
  const terms = query.toLowerCase().split(/[^a-z0-9]+/).filter((term) => term.length > 2);
  if (!terms.length) return 0;
  return terms.reduce((score, term) => score + (text.includes(term) ? 1 : 0), 0) / terms.length;
}

function answerFromEvidence(query: string, document: Doc): string {
  const normalized = query.toLowerCase();
  if (normalized.includes("return") || normalized.includes("refund")) {
    return "The returns policy allows unused items to be returned within 30 calendar days of confirmed delivery. The item must be in its original packaging and include the order reference.";
  }
  if (normalized.includes("delivery") || normalized.includes("dispatch") || normalized.includes("tracking")) {
    return "The fulfilment guidance sets a one-business-day target for picking and packing after payment and inventory reservation. Standard domestic delivery is typically two to five business days after dispatch. A 48-hour scan gap triggers a carrier trace.";
  }
  if (normalized.includes("address") || normalized.includes("cancel") || normalized.includes("exception")) {
    return "Keep the order on hold while the submitted address is checked against the customer's latest confirmed details. Record the discrepancy and obtain clarification before changing the destination or releasing the hold.";
  }
  if (normalized.includes("role") || normalized.includes("permission") || normalized.includes("approval") || normalized.includes("export")) {
    return "Owners and authorized administrators can review governed exports. Administrators cannot approve their own requests. Viewers can inspect source material and saved answers but cannot upload, delete, or decide approvals.";
  }
  return "The most relevant source is " + document.filename + ". " + (document.content || "").slice(0, 420);
}

export async function streamChat(
  session: Session,
  query: string,
  conversationId: string | null,
  handlers: StreamHandlers,
): Promise<void> {
  try {
    currentUser(session);
    const store = readStore();
    let conversation = conversationId
      ? store.conversations.find((item) => item.id === conversationId)
      : undefined;
    if (!conversation) {
      conversation = {
        id: "conversation-demo-" + String(store.nextConversationId++).padStart(3, "0"),
        title: query.slice(0, 64),
        metadata: { demo_seed_version: 1, locally_created: true },
        messages: [],
      };
      store.conversations.unshift(conversation);
    }

    const ranked = store.documents
      .filter((document) => document.visibility === "organization" && document.status === "ready")
      .map((document) => ({ document, score: scoreDocument(document, query) }))
      .filter((item) => item.score > 0)
      .sort((left, right) => right.score - left.score)
      .slice(0, 3);
    const hasEvidence = ranked.length > 0;
    const citations = ranked.map((item, index) => ({
      ...citation(item.document, index + 1),
      score: Math.min(0.98, 0.72 + item.score * 0.26),
    }));
    const answer = hasEvidence
      ? answerFromEvidence(query, ranked[0].document)
      : "I could not find relevant information in the currently indexed demo documents. No answer is being presented as verified evidence.";
    const userMessage: StoredMessage = {
      id: "message-" + store.nextMessageId++,
      role: "user",
      content: query,
      metadata: { locally_created: true },
    };
    const assistantMessage: StoredMessage = {
      id: "message-" + store.nextMessageId++,
      role: "assistant",
      content: answer,
      citations,
      metadata: { locally_created: true, insufficient_evidence: !hasEvidence, model: "local-demo-retrieval" },
    };
    conversation.messages.push(userMessage, assistantMessage);
    writeStore(store);

    handlers.onStart(conversation.id);
    for (let index = 0; index < answer.length; index += 22) {
      await new Promise((resolve) => window.setTimeout(resolve, 12));
      handlers.onToken(answer.slice(index, index + 22));
    }
    citations.forEach((item) => handlers.onCitation(item));
    handlers.onEnd({ insufficient_evidence: !hasEvidence });
  } catch (cause) {
    handlers.onError(cause instanceof Error ? cause.message : "The local demo could not answer this question.");
  }
}
