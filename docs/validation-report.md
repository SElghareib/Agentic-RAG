# Validation report

## Environment

- Python 3.11.18
- Node 20.20.2
- PostgreSQL 17 with pgvector
- Redis 8 (installed for worker readiness; not load-tested)
- Validation host: 2 GB RAM, no Docker daemon

## Executed checks

| Check | Result |
|---|---|
| `ruff check app tests alembic scripts` | Passed |
| `black --check app tests alembic scripts` | Passed |
| `alembic upgrade head` | Passed through migration 003 |
| `pytest -q` | 40 passed |
| Native API startup | Passed |
| `GET /health` | 200 |
| `GET /` | 200 |
| Frontend `npm ci` | Passed on local disk |
| Frontend `npm run build` | Passed |
| Benchmark orchestration | Passed with deterministic test vectors |
| Real BGE-M3 benchmark | Blocked: checkpoint requires more RAM than available |
| Docker Compose boot | Not run: Docker daemon unavailable |

## Test coverage by behavior

- Registration, login, organization creation
- Upload validation and file signatures
- asynchronous enqueue boundary
- parsing, chunking, deterministic embedding, transactional persistence
- hybrid retrieval against real pgvector/PostgreSQL
- grounded answer and structured citation mapping with a fake LLM
- SSE streaming and citation events
- duplicate and concurrent duplicate uploads
- cross-organization denial
- private-document isolation within one organization
- insufficient-evidence abstention without an LLM call
- short-document retention
- evaluation metrics and dataset shape

## Interpretation

The integration suite validates application plumbing, SQL, persistence, and policy. It deliberately replaces embedding and LLM boundaries with deterministic fakes so CI remains fast and free. It does not validate semantic retrieval quality or real model behavior.

The deterministic benchmark run is an orchestration smoke test only. Its metrics must not be presented as BGE-M3 quality results.
