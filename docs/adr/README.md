# Architecture Decision Records

Short records of the main design choices and their trade-offs. Statuses say "not yet validated at runtime" because the stack has not been booted end to end.

- [0001: Use PostgreSQL with pgvector as the only datastore](0001-pgvector-in-postgres.md)
- [0002: Hybrid retrieval with weighted Reciprocal Rank Fusion](0002-hybrid-search-with-weighted-rrf.md)
- [0003: Generate embeddings locally with BGE-M3](0003-local-bge-m3-embeddings.md)
- [0004: Ingest documents asynchronously with Celery and Redis](0004-celery-for-ingestion.md)
- [0005: Tenant isolation and document visibility in application queries](0005-application-level-tenancy.md)
- [0006: Skip the LLM when retrieval finds nothing relevant](0006-insufficient-evidence-gate.md)
- [0007: Call Qwen through DashScope's OpenAI-compatible endpoint with httpx](0007-qwen-over-openai-compatible-http.md)
