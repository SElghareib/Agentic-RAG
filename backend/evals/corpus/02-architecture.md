# System architecture

The Next.js frontend communicates with a FastAPI backend through REST and Server-Sent Events. PostgreSQL with pgvector is the only primary datastore. Redis is the Celery broker and result backend.

Document ingestion runs asynchronously in a Celery worker. The API and worker share PostgreSQL and an uploads volume. Qwen through DashScope generates answers. OpenTelemetry exports traces to Jaeger.

The chunks table stores 1024-dimensional BGE-M3 embeddings, generated English tsvector keywords, organization IDs, document IDs, and JSONB metadata. An HNSW index supports cosine vector search and a GIN index supports full-text search.

Conversations and messages persist multi-turn history. Evaluation runs persist aggregate retrieval metrics and detailed results. The request_traces table is defined but not currently written.
