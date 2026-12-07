# ADR 0002: Hybrid retrieval with weighted Reciprocal Rank Fusion

Status: Accepted (not yet validated at runtime)

## Context
Dense vectors miss exact terms (names, identifiers, error codes); keyword search misses paraphrases. Their scores are on incompatible scales (cosine similarity vs `ts_rank`).

## Decision
Run vector search and Postgres full-text search, then fuse by rank: `score(d) = Σ weight_i / (60 + rank_i(d))`, default weights 0.5/0.5 (`HYBRID_SEARCH_ALPHA`, overridable per request). Keyword search uses `websearch_to_tsquery` and `ts_rank`.

## Consequences
+ Rank-based fusion needs no score normalisation.
- `ts_rank` is not BM25: it has no inverse-document-frequency weighting across the corpus, so rare terms are not boosted the way BM25 would boost them. Postgres has no built-in BM25.
- The two searches run sequentially because one `AsyncSession` cannot run concurrent statements.
- The 0.5 weight and k=60 are conventional defaults, not tuned on this data.
