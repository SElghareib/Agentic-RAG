# Agentic RAG

A multi-tenant document Q&A backend with hybrid retrieval, asynchronous ingestion, document-level access control, and source-linked answers.

**Stack:** Next.js · FastAPI · PostgreSQL + pgvector · Celery + Redis · local BGE-M3 embeddings · Qwen via DashScope · OpenTelemetry + Jaeger.

## Status

- Backend and frontend dependencies are locked.
- Backend lint, formatting, and **40 tests** pass, including real PostgreSQL integration tests.
- Database migrations pass on PostgreSQL 17 + pgvector.
- The Next.js production build passes.
- A 50-question retrieval corpus and offline benchmark runner are included.
- The full Docker Compose stack and real-model benchmark have **not** yet been verified in a clean environment. BGE-M3 requires a machine with at least 4 GB RAM; the current validation environment has 2 GB.

See [known limitations](#known-limitations) before using “production-ready” language.


## Product screenshot

![Agentic RAG workspace dashboard](screenshots/Agentic_Dashboard.png)

## Workspace UI

The Next.js workspace has a responsive document-and-chat layout:

- Sign in or create an account, then choose the organization context used for API requests.
- Upload PDF, DOCX, Markdown, and TXT sources as organization-shared or private documents.
- Monitor asynchronous ingestion and remove documents from the library.
- Ask a question and watch the answer stream into the conversation.
- Inspect cited source passages, chunk indexes, and the raw retrieval score returned by the backend.
- Start a new conversation or copy an answer. When evidence is insufficient, the interface surfaces that result rather than presenting an unsupported response.

On desktop, the document library and chat are side by side. On narrower screens, a workspace switcher lets the user move between the two views. The frontend uses system fonts and does not make third-party font requests.


## Shared demo accounts and sample data

Agentic-RAG uses the same three local demo identities as Nexus OMS and Aegis:

| Role | Email | Password |
|---|---|---|
| Owner / administrator | `admin@nexus.dev` | `NexusAdmin123!` |
| Administrator / operator | `operator@nexus.dev` | `NexusOperator123!` |
| Member / viewer | `viewer@nexus.dev` | `NexusViewer123!` |

The `DEMO_*_PASSWORD` settings can be overridden in `.env`. The seeder creates only missing accounts and preserves existing passwords. These credentials are local portfolio-demo credentials, not production defaults.

After the Compose stack is healthy and its migrations have completed, seed the common organization and demo content:

```bash
docker compose exec backend python -m scripts.seed_demo
```

The seeder creates the shared `Platform Demo Workspace` (organization ID `00000000-0000-0000-0000-000000000001` on a clean database), four organization-visible Markdown sources, and one five-question cited walkthrough for each demo account. On sign-in, the chat panel opens that saved walkthrough automatically; the source documents appear in the document library.

The first seed run embeds the four files using the configured local BGE-M3 model. It may download approximately 2.2 GB and needs at least 4 GB of available memory. It does not call Qwen or create Celery jobs. The operation is repeatable and does not run during application startup.

On a clean database the seeded organization uses `00000000-0000-0000-0000-000000000001`, which matches the example `SERVICE_CLIENTS_JSON` allowlist. If the seeder reuses an existing `Platform Demo Workspace` with another UUID, update both the RAG service client's `organization_ids` allowlist and Nexus `AGENTIC_RAG_ORGANIZATION_ID` to the UUID printed by the command.

## How it works

```text
upload → validate + hash → save → Celery → parse → chunk → embed → transactional store
question → guardrails → optional rewrite → embed → vector + keyword → RRF
         → evidence gate → optional rerank → Qwen → structured citations
```

- **Formats:** PDF (text only), Markdown, TXT, DOCX; 50 MB default limit.
- **Chunking:** custom header/paragraph chunking with a 512-character, 50-overlap fallback.
- **Embeddings:** local `BAAI/bge-m3`, 1,024 dimensions, normalized vectors.
- **Hybrid retrieval:** pgvector cosine search + PostgreSQL `websearch_to_tsquery`/`ts_rank`, fused with weighted RRF (`k=60`, default 0.5/0.5).
- **Evidence gate:** keyword match or cosine similarity ≥ 0.30; uncalibrated.
- **Access control:** organization scope plus `organization`/`private` document visibility.
- **Citations:** `[Source N]` markers map to chunk/document IDs, filenames, indexes, and excerpts.
- **Ingestion reliability:** retries, idempotent chunk replacement, SHA-256 dedup, and database uniqueness constraints.

## Quick start

```bash
cp .env.example .env
# Set DASHSCOPE_API_KEY and a strong API_SECRET_KEY
docker compose up --build
```

- UI: http://localhost:3002
- API docs: http://localhost:8003/docs
- Jaeger: http://localhost:16687

The first ingestion downloads BGE-M3 (~2.2 GB). Allow at least 4 GB RAM.

Detailed instructions: [Quickstart](docs/quickstart.md).

## Verify locally

```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install --index-url https://pypi.org/simple \
  --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.lock
ruff check app tests alembic scripts
black --check app tests alembic scripts
pytest

# Frontend
cd ../frontend
npm ci
npm run build
```

Integration tests require a migrated PostgreSQL database with pgvector. Set `DATABASE_URL` before running `pytest`. CI provisions this automatically.

## Evaluation

The built-in dataset contains **50 questions**: 45 answerable and 5 no-answer cases across eight synthetic corpus documents.

```bash
cd backend
python -m scripts.benchmark_retrieval --weights 0,0.5,1 --output evals/latest.json
```

The benchmark makes no LLM calls. It reports Hit@k, Precision@k, MRR, abstention/false-evidence rates, and p50/p95 retrieval latency.

Methodology and current evidence: [Evaluation](docs/evaluation.md).

## Documentation

- [Quickstart](docs/quickstart.md)
- [Architecture](docs/architecture.md)
- [Architecture decisions](docs/adr/README.md)
- [API guide](docs/api.md)
- [Service integrations](docs/integrations.md)
- [Evaluation](docs/evaluation.md)
- [Performance](docs/performance.md)
- [Operations runbook](docs/runbook.md)
- [Threat model](docs/threat-model.md)
- [Delivery plan and sprint log](docs/delivery-plan.md)

## Known limitations

- Docker Compose has not been booted in the current validation environment.
- The real BGE-M3 benchmark is blocked by the 2 GB validation host; no quality or latency numbers are claimed.
- Integration tests use deterministic embeddings and a fake LLM at model boundaries; they validate plumbing, retrieval SQL, persistence, and policy—not model quality.
- No OCR, table extraction, page-anchored citations, or citation-support verification.
- No groundedness, answer-relevance, citation-precision, or hallucination evaluator.
- Authorization is application-level, not PostgreSQL RLS.
- No load test, orphan-file sweeper, or dead-letter queue.
- Rate limiting is per IP; CORS must be configured for deployment.
