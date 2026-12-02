# ADR 0001: Use PostgreSQL with pgvector as the only datastore

Status: Accepted (not yet validated at runtime)

## Context
Vectors, text search, documents, users and conversations all need storing. A dedicated vector database (Qdrant, Pinecone, Weaviate) would add a second system to deploy, back up and keep consistent with the relational data.

## Decision
Store embeddings in Postgres using pgvector (`vector(1024)` with an HNSW cosine index) and keep full-text search in the same table via a generated `tsvector` column with a GIN index.

## Consequences
+ One system to run; document deletes cascade to chunks; org and visibility filters apply in the same SQL as the similarity search.
+ Keyword and vector candidates come from one transaction snapshot.
- Vector search shares CPU and memory with transactional load; very large corpora may eventually need a dedicated engine.
- HNSW was chosen over IVFFlat because IVFFlat's clustering is built from existing rows and gives poor recall when created on an empty table, as in a fresh migration. Recall and latency at scale have not been measured.
