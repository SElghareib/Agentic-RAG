# System Architecture

> Describes what the code does today. PostgreSQL integration tests and native API checks pass; the full Docker Compose stack and real-model benchmark remain unverified. See the README's *Known limitations*. Design decisions and trade-offs are in [`docs/adr/`](adr/).

## Components

```mermaid
flowchart LR
    UI[Next.js UI] -->|REST + SSE| API[FastAPI API]
    API -->|enqueue| R[(Redis)]
    R --> W[Celery worker]
    W -->|chunks + vectors| PG[(PostgreSQL + pgvector)]
    API -->|hybrid search| PG
    API -->|chat completions| Q[Qwen via DashScope]
    API & W -. OTLP traces .-> J[Jaeger]
    W --- F[(uploads volume)]
    API --- F
```

The API and the worker run in separate containers and share two things: the Postgres database and the `uploads` volume that holds the original files.

## Ingestion

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant W as Worker
    participant D as Postgres
    C->>A: POST /api/v1/documents/ (file, visibility)
    A->>A: validate type/size, SHA-256, dedup check
    A->>D: insert document (status=processing)
    A->>A: save file to /data/uploads/{org}/{doc_id}.ext
    A-->>W: enqueue process_document_task
    A-->>C: 201 {id, status: processing}
    W->>W: parse → chunk → embed (BGE-M3)
    W->>D: delete old chunks, insert new, status=ready (one transaction)
    Note over W,D: permanent error → status=failed; transient error → retry with backoff
```

- **Parsing:** `pypdf` (PDF, text only), `python-docx`, Markdown and plain text.
- **Chunking:** paragraph- and header-aware, 512 characters with 50 overlap, falling back to fixed-size windows.
- **Idempotence:** every run replaces the document's chunks, so retries and reprocessing never leave duplicates or partial sets.
- **Duplicates:** same file hash within an organization, checked against `ready` and `processing` documents the user can see.

## Query

```mermaid
flowchart TD
    Q[Question] --> G[Input guardrails on the typed text]
    G --> RW{Follow-up?}
    RW -->|yes| REW[LLM rewrite to standalone query]
    RW -->|no| E
    REW --> E[Embed query with BGE-M3]
    E --> VS[Vector search: cosine, HNSW]
    VS --> KS[Keyword search: tsvector, ts_rank]
    KS --> F[Weighted RRF fusion, k=60]
    F --> T{Relevance filter}
    T -->|nothing passes| N["'Not enough information' (LLM not called)"]
    T -->|passes| RR[Optional cross-encoder rerank]
    RR --> P[Prompt with numbered sources]
    P --> L[Qwen]
    L --> C["Map [Source N] markers to chunks"]
    C --> R[Answer + citations]
```

- Vector and keyword searches run one after the other on one session (an `AsyncSession` can't run concurrent statements); each is wrapped in a savepoint so a failure doesn't discard pending writes.
- **Relevance filter:** a result survives if it has a keyword match or its cosine similarity is at least `RETRIEVAL_MIN_SIMILARITY` (uncalibrated).
- **Citations:** `[Source N]` markers in the answer are mapped to retrieved chunks. Markers outside the retrieved range are dropped. Whether a chunk actually supports the claim is not checked.
- **Streaming:** `POST /api/v1/chat/stream` sends SSE events `start`, `token`, `citation`, `end`, `error`. The stream opens its own DB session because it outlives the request's dependency scope.

## Access control

```
Request → rate limit (per IP) → JWT user → organization membership → document visibility → query
```

- Isolation is enforced in application queries (`organization_id` filters plus a visibility sub-select), **not** by Postgres row-level security. A new query that forgets the filter would leak data; the helpers in `services/retrieval/access.py` exist to prevent that.
- `visibility = organization` (default) is readable by every member; `private` only by the uploader.
- There are no roles, sharing lists or admin overrides.

## Data model

| Table | Purpose |
|---|---|
| `organizations`, `users`, `organization_members` | tenancy and auth |
| `documents` | file metadata, `status`, `visibility`, `file_hash`, JSONB `metadata` |
| `chunks` | text, `embedding vector(1024)` (HNSW), generated `keywords tsvector` (GIN), JSONB `metadata` |
| `conversations`, `messages` | multi-turn history; messages hold `citations` JSONB |
| `request_traces` | defined but **not written by any code yet** |
| `evaluation_runs` | results of `POST /api/v1/evals/run` |

In Python the JSONB `metadata` columns are the attribute `meta` because `metadata` is reserved by SQLAlchemy.

## Observability

OpenTelemetry auto-instrumentation covers FastAPI, SQLAlchemy, Redis, HTTPX and Celery, exported over OTLP to Jaeger (and to the console in development). Each response carries an `X-Trace-ID` header. There are no custom spans around retrieval or generation phases yet. See [`observability.md`](observability.md) for setup.

## Code map

```
backend/app/
  api/routes/        auth, documents, retrieval, chat, conversations, evals
  core/              config, database, security, observability
  models/            SQLAlchemy models
  services/
    ingestion/       parser, chunker, embedder, storage
    retrieval/       vector, keyword, hybrid, reranker, access
    generation/      rag_service (orchestration, citations)
    llm/             provider (httpx client), prompts
    memory/          history, query_rewriter
    guardrails/      safety
  tasks/             celery_app, ingestion_task
  evals/             dataset.json, metrics, runner
frontend/src/        Next.js app (app/, components/, lib/api.ts)
```
