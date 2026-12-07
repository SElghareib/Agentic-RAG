# API guide

Base path: `/api/v1`. Interactive OpenAPI documentation is available at `/docs`.

## Authentication

Register with `POST /auth/register`, then login with `POST /auth/login` using OAuth2 form fields `username` and `password`. Send:

```http
Authorization: Bearer <token>
X-Organization-ID: <organization-id>
```

The organization header is optional when the user belongs to one organization.

## Documents

- `POST /documents/` — multipart upload; `visibility` is `organization` or `private`.
- `GET /documents/` — paginated visible documents.
- `GET /documents/{id}` — status and metadata.
- `POST /documents/{id}/reprocess` — replace chunks and re-embed.
- `DELETE /documents/{id}` — delete document, chunks, and stored file.

Upload returns `201` with `processing` status. Poll until `ready` or `failed`.

## Retrieval

- `POST /retrieval/search` — hybrid retrieval with optional `document_ids`, `top_k`, and `vector_weight`.
- `GET /retrieval/chunks/{chunk_id}` — visible chunk detail.

## Chat

- `POST /chat/` — answer with structured citations.
- `POST /chat/stream` — SSE events: `start`, `token`, `citation`, `end`, `error`.

Example:

```json
{"query": "What database does Project Atlas use?", "top_k": 5}
```

If retrieval finds no sufficient evidence, `insufficient_evidence` is true and the LLM is not called.

## Evaluation

- `POST /evals/run` — run the 50-question retrieval dataset for the current organization.
- `GET /evals/metrics` — latest aggregate metrics.
- `GET /evals/history` — recent runs.

The built-in corpus must be ingested into the organization before answerable questions can pass.
