# Operations runbook

## Start and stop

```bash
docker compose up --build -d
docker compose logs -f backend celery-worker
docker compose down
```

`docker compose down -v` deletes database and upload data.

## Health

- `GET /health` checks process liveness.
- Database availability is checked during API startup.
- Jaeger: http://localhost:16686

## Migrations

```bash
docker compose exec backend alembic upgrade head
```

Alembic uses synchronous psycopg2; the application uses asyncpg. Migration 003 adds partial unique indexes for concurrent ingestion deduplication.

## Ingestion stuck in processing

1. Inspect worker logs: `docker compose logs -f celery-worker`.
2. Check Redis: `docker compose exec redis redis-cli ping`.
3. Check the uploads volume is shared and writable.
4. Retry with `POST /api/v1/documents/{id}/reprocess`.
5. If the file is missing or unparseable, the document should be `failed` with an error message.

## API starts but database fails

- Verify PostgreSQL health and credentials.
- Confirm the `vector` extension is available.
- Run migrations explicitly and inspect the error.

## LLM returns 401

DashScope keys are region-specific. Ensure `DASHSCOPE_API_KEY` and `QWEN_BASE_URL` use the same region.

## Worker dies repeatedly

- Check available RAM; BGE-M3 needs a multi-GB working set.
- Inspect Celery hard/soft time limits.
- Check database connection limits.
- Review retry count and permanent failure messages.

## Recovery gaps

- No orphan-file sweeper yet.
- No dead-letter queue yet.
- File writes and database commits are not atomic.
- No automated backup/restore drill yet.
