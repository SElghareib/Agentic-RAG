# ADR 0004: Ingest documents asynchronously with Celery and Redis

Status: Accepted (not yet validated at runtime)

## Context
Parsing and embedding a document takes seconds to minutes and must not hold an HTTP request open.

## Decision
The upload endpoint stores the file and a `processing` row, then enqueues a Celery task. The worker acknowledges late, prefetches one task, and applies time limits. The task is a synchronous function that runs the async pipeline under `asyncio.run` with its own `NullPool` engine, because pooled asyncpg connections are bound to one event loop.

## Consequences
+ Uploads return immediately; failures are isolated from the API process.
+ Idempotent: chunks are deleted and re-inserted in the same transaction as the status change, so a retry never leaves duplicates or a half-written document.
+ Permanent errors (no text, missing file) fail immediately; transient ones retry with exponential backoff up to 3 times.
- The API and worker must share the upload directory (a named volume in compose); S3 or similar would be needed for multiple hosts.
- A new engine per task costs a connection setup each time; acceptable at this volume.
