# Performance

## Status

No production performance numbers are available yet. The benchmark runner is implemented, but BGE-M3 could not be loaded on the 2 GB validation host.

Do not publish latency or accuracy claims until `docs/evaluation.md` includes a completed real-model report.

## Measurement plan

| Metric | Why it matters |
|---|---|
| Cold model load | First-request and first-ingestion experience |
| Embedding latency | Dominant ingestion and query cost on CPU |
| Retrieval p50/p95 | User-perceived search responsiveness |
| End-to-end answer latency | Full RAG experience |
| Time to first streamed token | Streaming UX |
| Ingestion throughput | Worker sizing |
| Error/retry rate | Reliability under dependency failure |

## Required environment record

Every report must include CPU, RAM, Python version, model revision, corpus size, chunk count, database version, top-k, weights, and whether the model cache was warm.

## Future load test

Use k6 or Locust against a seeded organization. Measure concurrent chat, upload, and worker throughput separately. Do not mix model cold-start with steady-state latency.
