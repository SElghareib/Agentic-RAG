# ADR 0003: Generate embeddings locally with BGE-M3

Status: Accepted (not yet validated at runtime)

## Context
Embeddings are needed at ingestion and for every query. A hosted embedding API adds per-call cost, latency and a second external dependency.

## Decision
Run `BAAI/bge-m3` through sentence-transformers inside the API and worker processes (1024 dimensions, normalised vectors, CPU by default). The model is loaded once per process and encoding runs in a thread so it does not block the event loop.

## Consequences
+ No per-token embedding cost; documents never leave the deployment for embedding; multilingual.
- ~2 GB model download on first use and several GB of RAM per process; CPU encoding is slow for large uploads.
- Changing the model means re-embedding everything, and the column dimension (1024) is fixed in the migration.
- Queries currently get an English-BGE-style instruction prefix that BGE-M3 does not require. Compare retrieval with and without it.
