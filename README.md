# RAG Assistant

A multi-tenant document Q&A backend: upload PDF / Markdown / TXT / DOCX files, ask questions, get answers grounded in those documents with `[Source N]` citations.

**Stack:** Next.js (minimal UI) · FastAPI (async) · PostgreSQL + pgvector · Celery + Redis · BGE-M3 embeddings (local) · Qwen via DashScope's OpenAI-compatible API · OpenTelemetry + Jaeger.

> **Status: not yet run end to end.** The backend was repaired and checked statically (compile, lint, unit tests of pure logic). The frontend was written without ever being installed, type-checked or opened in a browser. The full stack has not been booted and no quality or latency numbers have been measured. See [Known limitations](#known-limitations).

## How it works

```
upload ─▶ API: validate, SHA-256 dedup, save file, enqueue ──▶ Celery worker
                                                               parse ▶ chunk ▶ embed (BGE-M3) ▶ store
question ─▶ API: guardrails ▶ (rewrite follow-up) ▶ embed query
            ▶ vector search + keyword search ▶ weighted RRF ▶ relevance filter
            ▶ prompt ▶ Qwen ▶ [Source N] → structured citations
```

- **Ingestion** — `pypdf`, `python-docx`, or plain read; paragraph/header-aware chunking with a fixed-size fallback (512 chars, 50 overlap). Runs in Celery, idempotent (a retry replaces the document's chunks), retries transient failures with exponential backoff, marks permanent failures (no text, missing file) `failed` immediately.
- **Hybrid search** — pgvector cosine search (HNSW index) and Postgres full-text search (`websearch_to_tsquery` + `ts_rank`, which is **not** BM25), fused with weighted Reciprocal Rank Fusion (k = 60, 0.5/0.5 by default, `vector_weight` per request). The two queries run sequentially on one session.
- **Insufficient evidence** — a result counts only if it has a keyword match or cosine similarity ≥ `RETRIEVAL_MIN_SIMILARITY` (default 0.30, **uncalibrated**). If nothing survives, the API answers "I don't have enough information…" with `insufficient_evidence: true` and does not call the LLM.
- **Citations** — the model is prompted to write `[Source N]`; the API maps each N to the retrieved chunk and returns `chunk_id`, `document_id`, `filename`, `chunk_index`, `text` (first 500 chars) and score. Markers that point outside the retrieved set are dropped. Citation correctness (does the chunk support the claim?) is not verified.
- **Multi-turn** — follow-ups are rewritten into standalone queries by the LLM using recent conversation history (up to `MEMORY_WINDOW_SIZE` messages loaded, last 5 sent to the rewriter).
- **Access control** — every query is filtered by `organization_id`, with membership checked from the JWT user. Each document has a `visibility`: `organization` (default, all members) or `private` (uploader only). Private documents are excluded from other users' search, document listing, chunk lookup and duplicate detection. There are no roles or sharing lists beyond that.
- **Guardrails** — regex checks for common prompt-injection phrases on what the user typed (optional LLM check via `GUARDRAILS_USE_LLM`). Optional masking of emails/US phone numbers in non-streaming answers via `GUARDRAILS_REDACT_OUTPUT_PII` (off by default; streamed answers are not filtered).

## Run it

```bash
cp .env.example .env     # set DASHSCOPE_API_KEY; keep QWEN_BASE_URL in the same region as the key
docker compose up --build
```

- UI: http://localhost:3000 · API docs: http://localhost:8000/docs · Jaeger: http://localhost:16686
- The first ingestion downloads BGE-M3 (~2 GB) into the `hf_cache` volume.
- DashScope API keys are region-specific; a key and base URL from different regions return 401.

Typical flow: `POST /api/v1/auth/register` → `POST /api/v1/auth/login` → `POST /api/v1/auth/organizations` → `POST /api/v1/documents/` (multipart `file`, optional `visibility`) → poll `GET /api/v1/documents/{id}` until `ready` → `POST /api/v1/chat/` or `/api/v1/chat/stream` with `{"query": "..."}`. Send `X-Organization-ID` if the user belongs to several organizations.

## Evaluation

`POST /api/v1/evals/run` runs the golden dataset (`backend/app/evals/dataset.json`) through retrieval only (no LLM call) and reports hit-rate@k, precision@k and MRR plus retrieval latency. A retrieved chunk is "relevant" if it contains one of the query's `relevant_phrases`. The built-in dataset has **3 questions about this project**, so ingest this README and `docs/` first. It is a smoke test, not a benchmark.

Not implemented: NDCG, LLM-as-judge groundedness/relevance, citation accuracy, hallucination rate.

## Known limitations

- Never booted end to end in the environment where it was repaired: migrations, the Celery worker, embedding and DashScope calls are untested.
- Tests cover pure logic only (chunking, metrics, guardrail patterns, citation mapping, access clause, storage paths); no integration tests. Some skip when dependencies aren't installed. Run `pytest` inside the backend container.
- The frontend is a minimal single-page UI (login, upload, document list, streaming chat with sources). It has no lockfile, no tests, and has never been built.
- Duplicate detection is by file hash within an organization, against `ready` and `processing` documents only.
- Reranking is optional and off by default (`RERANK_ENABLED=true` loads `BAAI/bge-reranker-v2-m3`). It is unevaluated: compare `/evals/run` with it on and off and keep it only if the numbers improve.
- The query-embedding instruction prefix is the English-BGE convention; BGE-M3 does not need it. Worth A/B testing.
- The relevance threshold is a guess until tuned on labelled data.
- Rate limiting is per client IP (default 60/min), not per user.
- PDFs are text-extracted only: no OCR, no table handling, no page numbers in citations.

## Layout

```
backend/app/
  api/routes/    auth, documents, retrieval, chat, conversations, evals
  core/          config, database, security, observability
  models/        SQLAlchemy models (JSONB "metadata" columns are the `meta` attribute)
  services/      ingestion, retrieval, generation, llm, memory, guardrails
  tasks/         Celery app + ingestion task
frontend/src/    Next.js app (app/, components/, lib/api.ts)
  evals/         dataset + retrieval metrics
backend/alembic/ migrations (pgvector, HNSW + GIN indexes)
```

## Documentation

- [Architecture](docs/architecture.md) · [Decision records](docs/adr/README.md) · [Observability](docs/observability.md)
- [Contributing](CONTRIBUTING.md) · [Security policy](SECURITY.md)

## License

MIT, see `LICENSE`.
