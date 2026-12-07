# Operations and reliability

Docker Compose starts PostgreSQL with pgvector, Redis, Jaeger, the FastAPI backend, a Celery worker, and the Next.js frontend.

Celery uses late acknowledgement, rejection on worker loss, prefetch multiplier one, a 15-minute hard time limit, and a 14-minute soft time limit. Results expire after one hour.

The API health endpoint is /health. Database migrations run with Alembic. Alembic uses psycopg2 synchronously while the application uses asyncpg asynchronously.

OpenTelemetry instruments FastAPI, SQLAlchemy, Redis, HTTPX, and Celery. Responses include an X-Trace-ID header. Custom spans around individual retrieval phases are not implemented.

Backend dependencies are locked in requirements.lock and frontend dependencies in package-lock.json. CI runs linting, format checks, database migrations, unit tests, integration tests, and a frontend production build.

File storage and PostgreSQL are not atomic. There is no orphan-file sweeper or dead-letter queue. The stack has not been load-tested.
