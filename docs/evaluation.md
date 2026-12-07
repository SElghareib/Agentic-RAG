# Evaluation

## Current evidence

| Check | Status |
|---|---|
| Unit tests | Passed |
| PostgreSQL integration tests | Passed |
| 50-question dataset | Implemented |
| Offline benchmark runner | Implemented and smoke-tested with deterministic vectors |
| Real BGE-M3 benchmark | Blocked by 2 GB host RAM |
| Answer-quality evaluation | Not implemented |

No retrieval-quality or latency numbers are claimed until the real-model benchmark is run on adequate hardware. The deterministic-vector run validates orchestration only and is not a quality result.

## Dataset

`backend/app/evals/dataset.json` contains 50 questions:

- 45 answerable questions across product, architecture, ingestion, retrieval, security, citations, evaluation, and operations;
- 5 no-answer questions for abstention analysis.

`backend/app/evals/corpus/` contains eight synthetic Markdown documents. The corpus is deliberately transparent and reproducible, but it is not a representative enterprise benchmark.

## Relevance definition

A retrieved chunk is relevant if it contains a configured phrase, case-insensitively. This proxy is easy to reproduce but weaker than human judgments. Expected answers are stored but not scored.

## Metrics

- Hit Rate@k
- Precision@k
- Mean Reciprocal Rank
- Retrieval latency: average, min, max, p50, p95
- No-answer abstention rate
- No-answer false-evidence rate

The API runner stores aggregate and detailed results. The offline benchmark compares vector weights and adds percentiles.

## Reproduce

```bash
cd backend
export DATABASE_URL=postgresql+asyncpg://raguser:ragpassword@localhost:5432/ragdb
python -m scripts.benchmark_retrieval --weights 0,0.5,1 --output evals/latest.json
```

The benchmark creates a temporary organization, ingests the corpus with the production chunking/embedding/retrieval path, runs all configurations, and cleans up.

## Next evaluation work

1. Run on a 4 GB+ host and publish the JSON report.
2. Replace phrase labels with graded human relevance judgments.
3. Add answer correctness, groundedness, and citation precision.
4. Analyze false positives and false abstentions.
5. Compare reranking on/off using the same corpus.
