# Evaluation methodology

The golden dataset contains 50 labelled questions across product, architecture, ingestion, retrieval, security, citations, and operations. Five questions have no answer in the corpus and test abstention.

Relevance is phrase-based. A retrieved chunk is relevant when its text contains a configured relevant phrase, case-insensitively. This is a smoke-test proxy, not a human relevance judgment.

The runner reports Hit Rate at k, Precision at k, Mean Reciprocal Rank, and retrieval latency. Unlabelled queries are skipped rather than scored as zero.

The production evaluation endpoint runs retrieval only and makes no LLM call. Expected answers are stored for future answer evaluation but are not scored.

Answer correctness, groundedness, citation precision, hallucination rate, and NDCG are not implemented. p50 and p95 latency are not reported by the API runner, although the offline benchmark can calculate them.
