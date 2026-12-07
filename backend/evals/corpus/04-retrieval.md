# Retrieval and generation

BGE-M3 runs locally through sentence-transformers and produces normalized 1024-dimensional vectors. The model is cached once per process. The default device is CPU and the batch size is 32.

Hybrid search combines pgvector cosine similarity with PostgreSQL full-text search. Keyword search uses websearch_to_tsquery and ts_rank, not BM25.

Each branch retrieves twice the requested top-k. Weighted Reciprocal Rank Fusion merges rankings by chunk ID using a constant of 60. Default weights are 0.5 vector and 0.5 keyword.

A result passes the evidence gate when it has a keyword match or cosine similarity of at least 0.30. This threshold is uncalibrated. If no result passes, the system skips the LLM and returns insufficient_evidence true.

An optional BGE reranker v2 M3 cross-encoder is disabled by default. Its quality and latency impact have not been measured.

Qwen generates answers from numbered context chunks. Follow-up questions are rewritten into standalone queries using recent conversation history.
