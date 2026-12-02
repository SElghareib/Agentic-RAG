# Contributing

Thanks for helping. This project is early: the stack has not yet been booted end to end (see the README's *Known limitations*), so bug reports with logs are especially valuable.

## Setup

```bash
cp .env.example .env          # set DASHSCOPE_API_KEY (region must match QWEN_BASE_URL)
docker compose up --build     # API :8000, UI :3000, Jaeger :16686
make migrate                  # if the API did not run migrations itself
```

Running the backend outside Docker needs Python 3.10+, PostgreSQL with the `vector` and `uuid-ossp` extensions, and Redis. Install with `pip install -e "backend[dev]"`, then `make dev-backend` and `make celery-worker`.

## Workflow

1. Branch from `main`: `feature/<short-name>` or `fix/<short-name>`.
2. Keep changes focused; one logical change per pull request.
3. Run `make lint` and `make test` before pushing.
4. Open a pull request describing what changed, why, and how you verified it. Say plainly what you did **not** verify (for example, "not run against a real database").

## Code style

- Python: `ruff` and `black`, line length 100, type hints on public functions.
- Async code: never call blocking functions (model inference, file parsing) on the event loop; use `asyncio.to_thread`. Never run concurrent statements on one `AsyncSession`.
- SQLAlchemy: the JSONB `metadata` column is the model attribute `meta`; `metadata` is reserved.
- Every query that touches documents or chunks must apply the organization filter and the visibility clause (`services/retrieval/access.py`). A query without them is a data leak.
- Don't put user-supplied filenames into file paths; use `storage_path_for`.
- Frontend: TypeScript strict mode; API calls go through `frontend/src/lib/api.ts`.

## Tests

- Backend tests live in `backend/tests/` and run with `pytest`. Tests of pure logic should not need the database or network; use fakes (see `test_reranker.py`).
- Add a test for every bug you fix.
- Some test files skip when optional packages are missing; check the skip count in your output.

## Database changes

Add an Alembic migration (`make migrate-create MSG="..."`) and keep the SQLAlchemy model in sync. Migrations must work on an empty database and have a working `downgrade`.

## Decisions

Significant design changes (storage, retrieval, auth, tenancy) need an ADR in `docs/adr/`: context, decision, consequences including the downsides.

## Retrieval and prompt changes

Don't claim an improvement without numbers. Run `POST /api/v1/evals/run` before and after on the same documents and include both results in the pull request.

## Security issues

Do not open a public issue. See [SECURITY.md](SECURITY.md).
